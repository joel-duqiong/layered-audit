# 本地补丁记录（第三方工具）

记录对**外部工具**打的本地补丁。插件/工具升级会覆盖这些改动，升级后需重新应用。

---

## 1. Understand-Anything 2.9.8 —— 文件遍历深度

**文件**
`~/.claude/plugins/cache/understand-anything/understand-anything/2.9.8/skills/understand-domain/extract-domain-context.py:31`

**改动**
```diff
- MAX_FILE_TREE_DEPTH = 6
+ MAX_FILE_TREE_DEPTH = 24
```

**为什么**
Java 项目的标准布局 `src/main/java/com/<org>/<app>/<package>/X.java` 已经到 6–8 层。
深度上限 6 会把整个子包**静默**切掉。在 jiuyan 上实测：

| | 修前 | 修后 |
|---|---|---|
| 源文件 | 1 | 63 |
| 入口点 | 0 | 12 |
| domain-context.json | 2 KB | 36 KB |

**危害**：被截断后下游 LLM 只拿到 1 个文件却照样产出「业务域分析」——
这是静默失败变成编造，比报错危险得多。

**替代办法（不改文件）**：把分析路径指到 `src/main/java`，深度从 4 算起。
```
/understand src/main/java --language zh
```

**已知但不影响功能的问题**：它把 Spring 的 `@RequestMapping` 标成
`Decorator route (Flask/FastAPI/NestJS)` —— 描述文字错，匹配本身是对的。

**升级后自检**
```bash
python3 <plugin>/skills/understand-domain/extract-domain-context.py <目标repo> | head -3
# 期望：Found <正确文件数> source files
```
