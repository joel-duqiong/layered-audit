# 外部基准评估（2026-12-02）

## 结论先说

**AACR-Bench 不是我们的尺子。** 实测判定,不是读分类得出的印象。

它量的是「通用代码评审意见是否成立」;我们做的是「Spring 应用有没有实现业务规则、写库链是否正确」。
两者在 Java 子集上的交集接近 0。

## 数据事实

| 项 | 值 |
|---|---|
| 数据集 | `Alibaba-Aone/aacr-bench`,Apache-2.0,2145 条评论(1505 正确 / 640 错误) |
| 可达性 | HuggingFace 直连不通,**经 hf-mirror.com 可下**(`dataset.json` 2.1MB) |
| 字段 | `pr_url` / `pr_source_commit`(修复前) / `path` / `from_line` / `to_line` / `note` / `label` |
| Java 子集 | **272 条 / 30 个 PR / 5 个仓库** |

Java 五仓库:spring-ai-alibaba、dbeaver、elasticsearch、kestra、keycloak —— 四个是超大基础设施项目。

问题类型(Java,label=1,共 212 条):

| category | 条数 |
|---|---|
| Code Defect | 107 |
| Maintainability and Readability | 88 |
| Performance | 14 |
| Security Vulnerability | 3 |

## 冒烟测试:spring-ai-alibaba PR #869

稀疏检出(base `76c06b5`,只取 `alitranslate` 模块):832 KB / 3 个 Java 文件。

我们的管道产出:

```
oracle 0/0 | capability 缺上游 | architecture 缺上游 | emergence 缺上游
```

原因:库模块,无编译产物、无迁移/实体绑定 —— 属于本管道的适用域之外。

### 逐条对人工结论(4 条 label=1)

| 位置 | 人工问题 | 我们的规则能否覆盖 |
|---|---|---|
| AutoConfig:38 | 方法名带 `Function` 后缀但返回 service 实例 | ✗ 命名规范 |
| Properties:34 | 环境变量缺服务前缀,有命名冲突风险 | ✗ 配置命名 |
| Properties:38 | 凭证属性处理应统一到父类 | ✗ 可维护性 |
| Service:84 | 校验逻辑与实际参数矛盾 | ✗ 无 PRD,判不了 |

**0/4。** 关键词层面 57% 的「相关」是上界,不是检出率 —— 不拿它当成绩。

## 我们在四个真实仓库上的实际表现

| 项目 | 文件 | oracle | capability | architecture | emergence |
|---|---|---|---|---|---|
| jiuyan | 63 | 156/275 | **167/275** | 347/610 | 8385/148785 |
| demos/shop | 27 | 39/51 | 12/51 | 42/72 | 300/7021 |
| autoStress | 78 | 40/106 | **0/106** | — | 10153/233586 |
| emergentest | 101 | 37/48 | **0/48** | 630/1629 | 79003/673380 |

**capability 那列是核心**:自有仓库 167,陌生仓库 0。不是「陌生仓库没问题」,
是**绑定断了**(缺实体目录/迁移目录,规则连不到实现)。

## 顺带修掉的真 bug

emergentest 首轮**三条支柱直接崩**,根因是 OpenAPI 契约是 YAML 而三处硬解 JSON:

```
audit_entry 把 YAML 原样复制成 upstream/openapi.json
→ relation_net json.loads 抛错 → 图支柱 rc=1
→ capability / architecture / emergence 全 INCOMPLETE
```

表面上像「仓库有问题」,实际是我们不认 YAML。已修(提交 `d843ddf`)。



## 第一个外部真实项目：eladmin（2026-12-02）

`elunez/eladmin`，21.9k 星，**Java 8 / Spring Boot 2.7（javax）**，274 个 Java 文件，多模块。
这是用户要求的「真实开源项目」试跑。

**绑定成本（人工）**：5 个 `target/classes` 合并成一个目录、3 个 `domain` 目录合并、1 个 `sql` 目录
—— 入口只收单一路径，多模块必须手工拼。

**结果**：

| 支柱 | 数值 |
|---|---|
| oracle | 80/99 |
| capability | 3/99 |
| architecture | 0 违规（修掉误报后） |
| emergence | 1 条 unknown |

**零缺陷。** 机械上跑得通（四支柱都出数），检出上是 0。

### 过程中发现并修复了我们自己的两条误报

规则 ARCH-D6「private/包私有成员被其他类调用，封装边界穿透」在 eladmin 上报了 2 条：

- `TokenFilter#doFilter` → `TokenProvider#getAuthentication`
- `GenUtil#getGenMap` → `ColUtil#cloToJava`

两对类**都在同一个包**，同包访问包私有成员是合法 Java。规则缺了「同包豁免」，已修并加守卫。
这类错误只有在陌生代码上才会暴露 —— 自己写的代码永远碰不到。

### 结论

1. **通用化没做成**：绑定要人工拼，多模块是硬伤。
2. **召回接近 0**：在一个真实项目上一条都没报。这不是「项目干净」，是检测器只认得 jiuyan 那套形状。
3. **误报会出现在陌生代码上**：2 条，已修；但不能假设这是最后一次。

## 召回：唯一一次真实对照（2026-12-02）

仓库只有 7 个动过后端的提交，其中 fix 类 2 个（另一个是加功能）。

**`dcc9b06 fix: allow lan cors requests` 同时引入了我们报出的两条缺陷：**

| 改动 | 后果 | 我们的对应条目 |
|---|---|---|
| `allowedOrigins` → `allowedOriginPatterns` | 空名单时 Spring 的 `applyPermitDefaultValues` 把 `allowedOrigins` 置 `*` → fail-open | `cors.empty_whitelist_fails_open` |
| 删掉 `address` 的 `@NotBlank` | DDL 仍是 `NOT NULL`，DTO 失去校验 | `dto.required_check_missing` |

**这是正面对照，但不是召回测量。** 我们是在修复后的代码上发现的，不是在当时预测的。
真正的召回需要「变更前跑一遍，看能否命中所修之物」—— 本仓库的后端修复提交太少（n=2），做不出统计。

## 召回状态：未知（这是当前第一风险）

试过的三个来源都不成立：

1. **AACR-Bench** —— 域不对（Java 子集 4 条抽样，我们 0/4）
2. **git 历史** —— 后端修复提交只有 2 个，做不出统计
3. **请人回忆** —— 样本小且依赖记忆

**因此：精度约 91%（抽样），召回未知。** 任何对外表述都必须同时说这两句，
只说精度不说召回，等于拿一半的真相去卖。

## 下一步该做什么(建议)

不再找「现成基准」,因为在我们的域里它不存在。改成两件可做的:

1. **精度审计**:63 条真实发现逐条回源码判真假,给出精度 —— 这是买主第一个会问的。
2. **已知缺陷复现**:请一位熟悉被测仓库的人,说出 2–3 个他记得的真实 bug,
   把代码回退到修复前,看我们能否命中。分母虽小,但**真**。

两者的共同点:**不需要外部基准,只需要真值和一次诚实的比对。**
