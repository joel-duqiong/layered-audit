# 公司真实项目使用手册（Qoder）

> 目标：让你在 Qoder 里对**公司真实项目**跑这套「功能地图 → 主流程 → 规则对账 → 运行时证据」审计。
> 原则：不改被测仓库、不碰生产数据、每条结论可回指、AI 只出候选。

---

## 0. 前置条件

- 被测项目：Java + Maven（当前工具链只支持这个；非 Java 需要另做采集层）
- 能看到：`pom.xml`、源码、迁移 SQL / `docs/`（有 PRD 最好）
- 能启动：测试环境或本地可起的服务、测试账号（不要用生产账号/数据）
- 本审计工作区：`/Users/june/.cc-weixin/workspace/layered-audit`（工具、skill、流程都在这里）

**强烈建议**：不要直接对公司的唯一仓库跑；先 `git clone` 一个工作副本，或确认仓库可写目录不会被工具污染（Spoon/Maven 可能在项目下生成 `target/`）。

---

## 1. 让 Qoder 认识这套能力（三选一）

### 方式 A：在本审计工作区里跑（推荐，零侵入）

1. 用 Qoder 打开 `/Users/june/.cc-weixin/workspace/layered-audit`
2. 这个仓库里已经有 `.qoder/skills/project-audit/SKILL.md`，Qoder 会自动识别（你在技能列表里能看到 `project-audit`）
3. 对话里直接说：`用 project-audit 技能，审计 /path/to/company-project`
4. 所有命令都带 `--repo /path/to/company-project`，产物写到 `/tmp/audit-company`

### 方式 B：把 skill 复制到公司项目

```bash
mkdir -p /path/to/company-project/.qoder/skills
cp -R /Users/june/.cc-weixin/workspace/layered-audit/.qoder/skills/project-audit \
      /path/to/company-project/.qoder/skills/
```

然后公司项目里直接说 `用 project-audit 技能审计本项目`。
注意：这会给公司项目增加一个目录；不想提交就加进 `.git/info/exclude`。

### 方式 C：复制到 Qoder 用户技能目录

如果公司项目不方便改，可把 `project-audit` 复制到 Qoder 的用户资源目录（`~/.qoder-cn/skills/` 或你 Qoder 版本对应的技能目录），全局可用。

---

## 2. 一次最小可行跑法（30 分钟，不启动服务）

在 Qoder 对话里粘贴：

```
用 project-audit 技能，对 /path/to/company-project 做静态审计：
1) 用 tts/spoon-export 导出模型（多模块用仓库根目录）
2) audit_entry --repo ... --out /tmp/audit-company --spoon ...
3) feature_map 生成功能地图
4) 如果有 docs/PRD，用 llm_extract --dry-run 先看提示词，再出候选，
   用 prose_candidates 做确定性校验
不要修改被测仓库；先给我：功能地图、覆盖范围、最确定的 5 条发现，其余标 unknown。
```

产物：
- `/tmp/audit-company/FEATURE_MAP.md`（系统能干什么）
- `/tmp/audit-company/upstream/*`（接口/表/关系网）
- `PROSE_CANDIDATES.md`（有文档时）

---

## 3. 加上运行时验证（PRD 项目最值）

需要：测试环境/本地可起的服务 + 测试账号。对话里补：

```
继续 P4 运行时验证：
- 先用 flow_runner 跑主流程（登录→核心业务→完成）
- 再用不变量检查：金额勾稽、库存增减、状态合法、退款/核销幂等
- 服务用测试环境，不要用生产；账号用测试账号
- 所有证据写 /tmp/audit-company/runtime.json
```

如果是 PRD 项目，再补：

```
以 PRD 为 oracle，逐条验证：权限（谁能做什么）、可见性（公开/仅链接/私有）、
同一对象的状态机、每日/定时类功能。每条给 PRD 行号 + 接口返回。
```

---

## 4. 用一个独立 Agent 复核（Qoder 里怎么做）

在 Qoder 对话里说：

```
新开一个 Agent（干净上下文）独立验证刚才的结论：
- 只给它仓库路径、测试账号、已生成的证据 JSON 路径
- 要求它逐条复跑关键请求，核对文档行号与代码行号
- 不允许修改仓库；结束后清理进程/容器
- 输出 PASS/FAIL/UNKNOWN 和证据路径
```

为什么要独立 Agent：防止主会话“自说自话”；独立上下文会重新读代码、重新发请求，能抓出主会话的误判（本项目已经用它抓到过 4 个漏判/越权问题）。

---

## 5. 公司环境安全边界（必须遵守）

- **只用工作副本**：不要对生产仓库直接跑；Spoon/Maven 可能生成 `target/`。
- **不碰生产数据**：运行时用测试环境/测试账号；数据库用副本或容器。
- **密钥不进提示词**：数据库密码、JWT secret 等用环境变量传入，不写进对话或报告。
- **报告脱敏**：对外报告隐藏内网地址、账号、密钥；保留文件行号即可。
- **零残留**：容器/临时数据库/探针数据用完即删；本项目的探针脚本都带清理步骤。

---

## 6. 产物与验收

| 产物 | 给谁 | 验收标准 |
|---|---|---|
| `FEATURE_MAP.md` | 你/老板 | 控制器/接口/表/枚举数量与实际相符 |
| `PRD_ENFORCEMENT.md` | 开发/QA | 每条规则有文档行号 + 代码行号 + 判定 |
| 运行时证据 JSON | 开发 | 每步 HTTP/状态/金额/库存可复现 |
| 一页纸 | 客户/管理层 | 结论 + 发现 + 复现命令 + 边界 |
| 覆盖说明 | 所有人 | 明说“没审什么”（前端/异常/并发） |

---

## 7. 常见失败与处理

| 现象 | 原因 | 处理 |
|---|---|---|
| Spoon 一个类都没有 | 不是 Maven / 多模块路径不对 | 用仓库根目录；确认 `pom.xml` |
| 接口/表为 0 | 无 Controller/无迁移 | 检查 `--docs/--migrations`；非 Java 项目不支持 |
| 文档规则 0 条 | 文档是散文/图片 | 用 A1 模型候选；仍无则只能做功能地图+运行时 |
| 服务起不来 | 缺 DB/Redis/配置 | 用测试环境或 docker；把启动命令告诉 Agent |
| 运行时结论可疑 | demo/H2 并发不真实 | 标 UNKNOWN；换 MySQL/真实测试环境再判 |

---

## 8. 直接可复制的三段提示词

**① 总审计**

```
用 project-audit 技能，对 <REPO> 做完整审计（P0→P5）。
不要修改仓库；产物写 <OUT>。
先读 docs/ 和 pom.xml，列出你实际用到的文档与迁移；
再给功能地图、覆盖范围、最确定的 5 条发现；不确定的标 unknown。
```

**② PRD 对账**

```
以 <PRD 路径> 为唯一 oracle，提取可判定规则（带文件:行号），
用 prose_candidates 做确定性校验；不要推断文档没写的内容。
范围不明确（如“核心表”）写进 ambiguity，等人确认。
```

**③ 独立验证**

```
新开一个 Agent 独立复核 <OUT> 里的结论：
给它仓库、测试账号、证据 JSON；要求逐条复跑、核对文档行号/代码行号；
不改仓库；结束清理；输出 PASS/FAIL/UNKNOWN。
```

---

## 9. Claude Code（CC）怎么用

同一套脚本与流程，CC 的入口是 `.claude/`。本仓库已经准备好：

```
.claude/skills/project-audit/SKILL.md     # 技能（与 .qoder 同源）
.claude/commands/audit.md                 # 斜杠命令 /audit
.claude/agents/independent-verifier.md    # 独立复核 subagent
```

### 用法 A：在本审计工作区打开 CC（推荐）

1. 用 Claude Code 打开 `/Users/june/.cc-weixin/workspace/layered-audit`
2. 直接输入：
   ```
   /audit /path/to/company-project
   ```
   或自然语言：`用 project-audit 技能审计 /path/to/company-project`
3. CC 会自动识别 `.claude/skills` 下的技能；`/audit` 是固定流程的命令包装。

### 用法 B：在公司项目里直接用

把技能复制到公司项目的 `.claude/skills/`：

```bash
mkdir -p /path/to/company-project/.claude/skills
cp -R /Users/june/.cc-weixin/workspace/layered-audit/.claude/skills/project-audit \
      /path/to/company-project/.claude/skills/
```

注意：技能里的脚本路径默认相对审计工作区。若公司项目里没有 `tools/`、`pilot/`，
要么把这两个目录一起复制过去，要么仍然在审计工作区执行、用 `--repo` 指向公司项目。

### 独立复核（CC subagent）

主会话跑完后说：

```
用 independent-verifier subagent 独立复核 /tmp/audit-company 里的结论；
给它仓库路径、测试账号、证据 JSON；不改仓库；结束清理。
```

CC 的 subagent 是独立上下文，效果与 Qoder 的独立 Agent 相同。

### CC 权限与安全建议

- 允许 Bash 执行 `mvn/java/docker/python3`，但产物限制在 `/tmp`；
- 被测仓库用工作副本或 worktree（`git worktree add`），避免污染主仓库；
- 生产密钥走环境变量，不进入对话与报告；
- 报告对外前做脱敏（内网地址、账号、密钥）。

### Qoder vs CC 对照

| 项 | Qoder | Claude Code |
|---|---|---|
| 技能目录 | `.qoder/skills/<name>/SKILL.md` | `.claude/skills/<name>/SKILL.md` |
| 固定流程命令 | 对话里点名 skill | `.claude/commands/audit.md` → `/audit` |
| 独立验证 | 新开 Agent | `.claude/agents/independent-verifier.md` subagent |
| 脚本 | 同一套 `tools/`、`pilot/` | 同一套 |
