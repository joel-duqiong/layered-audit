import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import spoon.Launcher;
import spoon.MavenLauncher;
import spoon.reflect.CtModel;
import spoon.reflect.code.CtInvocation;
import spoon.reflect.code.CtLiteral;
import spoon.reflect.code.CtNewClass;
import spoon.reflect.declaration.*;
import spoon.reflect.reference.CtExecutableReference;
import spoon.reflect.reference.CtTypeReference;
import spoon.reflect.visitor.filter.TypeFilter;

import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.*;

/**
 * 用 Spoon 建完整模型并导出 JSON，供 Python 侧消费。
 *
 * 目的：替掉「人工合并 target/classes、手工指定 entity 目录」那套绑定。
 * MavenLauncher 会读 pom、识别多模块、解析依赖类路径；失败时退回 noClasspath。
 *
 * 只导出**项目源码里的类型**（跳过库类型）。
 */
public final class Export {

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.err.println("usage: Export <project-root> <out.json> [complianceLevel]");
            System.exit(2);
        }
        Path project = Paths.get(args[0]).toAbsolutePath().normalize();
        Path out = Paths.get(args[1]);
        int compliance = args.length > 2 ? Integer.parseInt(args[2]) : 17;

        CtModel model;
        String mode;
        String note = "";
        try {
            MavenLauncher launcher = new MavenLauncher(project.toString(), MavenLauncher.SOURCE_TYPE.APP_SOURCE);
            launcher.getEnvironment().setComplianceLevel(compliance);
            // 容忍个别未解析类型：实测 eladmin 因 org.quartz.Scheduler 间接引用直接 AbortCompilation，
            // 整棵模型一个类都建不出来。noClasspath 只降级解析，不影响模块发现。
            launcher.getEnvironment().setNoClasspath(true);
            launcher.getEnvironment().setCommentEnabled(false);
            model = launcher.buildModel();
            mode = "maven";
        } catch (Throwable t) {
            note = "maven 失败，退回 noClasspath：" + t.getClass().getSimpleName() + ": " + t.getMessage();
            Launcher launcher = new Launcher();
            for (String src : sourceRoots(project)) {
                launcher.addInputResource(src);
            }
            launcher.getEnvironment().setNoClasspath(true);
            launcher.getEnvironment().setComplianceLevel(Math.min(compliance, 8));
            launcher.getEnvironment().setCommentEnabled(false);
            model = launcher.buildModel();
            mode = "noclasspath";
        }

        String root = project.toString();
        String realRoot = root;
        try {
            realRoot = project.toRealPath().toString();
        } catch (Throwable ignored) {
        }
        ObjectMapper om = new ObjectMapper();
        ObjectNode rootNode = om.createObjectNode();
        rootNode.put("schema", "spoon-export/1");
        rootNode.put("project", root);
        rootNode.put("mode", mode);
        if (!note.isEmpty()) rootNode.put("note", note);
        rootNode.put("compliance", compliance);

        ArrayNode classes = om.createArrayNode();
        int types = 0, skippedLib = 0;
        // 先收集项目内类型：调用解析要优先落到接收者的静态类型上。
        // 否则 userRepository.save() 会被解析成 JpaRepository.save（库接口），
        // 整条写库链（Service → Repository.save → table）会凭空消失。
        Set<String> projectClasses = new HashSet<>();
        List<CtType<?>> allTypes = new ArrayList<>();
        for (CtType<?> t : model.getAllTypes()) {
            allTypes.add(t);
            _collectNested(t, allTypes);
        }
        for (CtType<?> t : allTypes) {
            String f = positionFile(t);
            if (f != null && (f.startsWith(root) || f.startsWith(realRoot))) {
                projectClasses.add(t.getQualifiedName());
            }
        }
        for (CtType<?> t : allTypes) {
            String file = positionFile(t);
            boolean inProject = file != null && (file.startsWith(root) || file.startsWith(realRoot));
            if (!inProject) {
                skippedLib++;
                continue;
            }
            types++;
            ObjectNode c = om.createObjectNode();
            c.put("fqcn", t.getQualifiedName());
            c.put("file", relativize(file.startsWith(realRoot) ? realRoot : root, file));
            c.put("kind", t.isInterface() ? "interface" : (t.isEnum() ? "enum" : (t.isAnnotationType() ? "annotation" : "class")));
            c.put("abstract", t.isAbstract());
            c.put("annotations", annotations(t.getAnnotations()));
            CtTypeReference<?> sup = t.getSuperclass();
            c.put("superclass", sup == null ? null : sup.getQualifiedName());
            ArrayNode ifs = om.createArrayNode();
            for (CtTypeReference<?> i : t.getSuperInterfaces()) ifs.add(i.getQualifiedName());
            c.set("interfaces", ifs);

            ArrayNode fields = om.createArrayNode();
            for (CtField<?> f : t.getFields()) {
                ObjectNode fn = om.createObjectNode();
                fn.put("name", f.getSimpleName());
                fn.put("type", f.getType() == null ? "" : f.getType().getQualifiedName());
                fn.put("modifiers", mods(f.getModifiers()));
                fn.set("annotations", annotations(f.getAnnotations()));
                fields.add(fn);
            }
            c.set("fields", fields);

            ArrayNode methods = om.createArrayNode();
            for (CtMethod<?> m : t.getMethods()) {
                ObjectNode mn = om.createObjectNode();
                mn.put("name", m.getSimpleName());
                mn.put("return", m.getType() == null ? "" : m.getType().getQualifiedName());
                mn.put("modifiers", mods(m.getModifiers()));
                mn.set("annotations", annotations(m.getAnnotations()));
                ArrayNode params = om.createArrayNode();
                for (CtParameter<?> p : m.getParameters()) {
                    ObjectNode pn = om.createObjectNode();
                    pn.put("name", p.getSimpleName());
                    pn.put("type", p.getType() == null ? "" : p.getType().getQualifiedName());
                    pn.set("annotations", annotations(p.getAnnotations()));
                    params.add(pn);
                }
                mn.set("params", params);

                ArrayNode calls = om.createArrayNode();
                Set<String> seen = new LinkedHashSet<>();
                for (CtInvocation<?> inv : m.getElements(new TypeFilter<>(CtInvocation.class))) {
                    CtExecutableReference<?> ex = inv.getExecutable();
                    String target = null;
                    try {
                        // 优先接收者静态类型：userRepository.save() → UserRepository.save
                        if (inv.getTarget() != null && inv.getTarget().getType() != null) {
                            String tn = inv.getTarget().getType().getQualifiedName();
                            if (projectClasses.contains(tn)) {
                                target = tn + "#" + ex.getSimpleName();
                            }
                        }
                    } catch (Throwable ignored) {
                    }
                    String declared = null;
                    try {
                        CtTypeReference<?> decl = ex.getDeclaringType();
                        if (decl != null) declared = decl.getQualifiedName() + "#" + ex.getSimpleName();
                    } catch (Throwable ignored) {
                    }
                    if (target == null) target = declared;
                    if (target == null) target = "?" + "#" + ex.getSimpleName();
                    if (seen.add(target)) calls.add(target);
                    // 继承来的框架方法（如 JFinal Model#save、JpaRepository#save）：
                    // 接收者类型是项目类，但语义在声明类上。两者都留，否则框架语义会丢。
                    if (declared != null && !declared.equals(target)
                            && !projectClasses.contains(declared.split("#")[0])
                            && seen.add(declared)) {
                        calls.add(declared);
                    }
                }
                // 匿名/具名实例化也要留证据：new TimerTask(){...} 的父类型不在类型表里，
                // 只抓 CtInvocation 会漏掉整类自运行任务（实测 RuoYi 的 AsyncFactory）。
                for (CtNewClass<?> nc : m.getElements(new TypeFilter<>(CtNewClass.class))) {
                    try {
                        String tn = nc.getType() == null ? "" : nc.getType().getQualifiedName();
                        if (!tn.isEmpty() && seen.add(tn + "#<new>")) calls.add(tn + "#<new>");
                    } catch (Throwable ignored) {
                    }
                }
                mn.set("calls", calls);

                // SQL 字面量：映射到具体表的关键证据。
                // 只收看起来像 SQL 的字符串，避免把普通文本灌进来。
                ArrayNode sqls = om.createArrayNode();
                ArrayNode urls = om.createArrayNode();
                for (CtLiteral<?> lit : m.getElements(new TypeFilter<>(CtLiteral.class))) {
                    Object v;
                    try {
                        v = lit.getValue();
                    } catch (Throwable ignored) {
                        continue;
                    }
                    if (!(v instanceof String s)) {
                        continue;
                    }
                    if (looksSql(s)) {
                        sqls.add(s);
                    }
                    if (looksUrl(s)) {
                        urls.add(s.trim());
                    }
                }
                mn.set("sql", sqls);
                mn.set("urls", urls);

                methods.add(mn);
            }
            c.set("methods", methods);
            classes.add(c);
        }
        rootNode.set("classes", classes);
        ObjectNode counts = om.createObjectNode();
        counts.put("classes", types);
        counts.put("skipped_library_types", skippedLib);
        rootNode.set("counts", counts);

        om.writerWithDefaultPrettyPrinter().writeValue(out.toFile(), rootNode);
        System.out.println("mode=" + mode + " classes=" + types + " skippedLib=" + skippedLib + " -> " + out);
    }

    private static void _collectNested(CtType<?> t, List<CtType<?>> out) {
        for (CtType<?> n : t.getNestedTypes()) {
            out.add(n);
            _collectNested(n, out);
        }
    }

    private static boolean looksUrl(String s) {
        String t = s.trim().toLowerCase();
        return t.startsWith("http://") || t.startsWith("https://")
                || t.startsWith("tcp://") || t.startsWith("udp://")
                || t.startsWith("ws://") || t.startsWith("wss://");
    }

    private static boolean looksSql(String s) {
        String t = s.trim().toLowerCase();
        if (t.length() < 12) {
            return false;
        }
        return t.startsWith("select ") || t.startsWith("insert into")
                || t.startsWith("update ") || t.startsWith("delete from")
                || t.contains(" select ") || t.contains(" insert into ")
                || t.contains(" update ") || t.contains(" delete from ");
    }

    /** Spoon 的 Set.toString() 是 "[abstract, public]"，下游按 "public abstract" 解析 —— 必须归一。 */
    private static String mods(Set<ModifierKind> kinds) {
        List<String> xs = new ArrayList<>();
        for (ModifierKind k : kinds) {
            xs.add(k.toString().toLowerCase());
        }
        Collections.sort(xs);
        return String.join(" ", xs);
    }

    private static List<String> sourceRoots(Path project) {
        List<String> out = new ArrayList<>();
        try (var s = java.nio.file.Files.walk(project, 6)) {
            s.filter(p -> p.endsWith("src/main/java") && java.nio.file.Files.isDirectory(p))
                    .forEach(p -> out.add(p.toString()));
        } catch (Throwable ignored) {
        }
        if (out.isEmpty()) {
            out.add(project.resolve("src/main/java").toString());
        }
        return out;
    }

    private static String positionFile(CtElement e) {
        try {
            if (e.getPosition() != null && e.getPosition().isValidPosition() && e.getPosition().getFile() != null) {
                return e.getPosition().getFile().toString();
            }
        } catch (Throwable ignored) {
        }
        return null;
    }

    private static String relativize(String root, String file) {
        String r = root.endsWith("/") ? root : root + "/";
        return file.startsWith(r) ? file.substring(r.length()) : file;
    }

    private static ArrayNode annotations(Collection<? extends CtAnnotation<?>> anns) {
        ObjectMapper om = new ObjectMapper();
        ArrayNode a = om.createArrayNode();
        for (CtAnnotation<?> an : anns) {
            ObjectNode node = om.createObjectNode();
            try {
                node.put("type", an.getAnnotationType().getQualifiedName());
            } catch (Throwable ignored) {
                continue;
            }
            ObjectNode vals = om.createObjectNode();
            try {
                for (Map.Entry<String, spoon.reflect.code.CtExpression> e : an.getValues().entrySet()) {
                    vals.put(e.getKey(), exprText(e.getValue()));
                }
            } catch (Throwable ignored) {
            }
            node.set("values", vals);
            a.add(node);
        }
        return a;
    }

    /** 注解取值转成可被下游正则识别的形态：字符串带引号，数组写成 ["a", "b"]。 */
    private static String exprText(spoon.reflect.code.CtExpression<?> e) {
        if (e instanceof spoon.reflect.code.CtNewArray<?> arr) {
            List<String> items = new ArrayList<>();
            for (Object o : arr.getElements()) {
                items.add(exprText((spoon.reflect.code.CtExpression<?>) o));
            }
            return "[" + String.join(", ", items) + "]";
        }
        if (e instanceof spoon.reflect.code.CtLiteral<?> lit) {
            Object v = lit.getValue();
            return v instanceof String ? "\"" + v + "\"" : String.valueOf(v);
        }
        return String.valueOf(e);
    }
}
