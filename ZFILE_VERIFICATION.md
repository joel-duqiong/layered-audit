# ZFile 复用验证报告（全新真实项目）

> 目标：拿一个**没用过**的真实开源项目，按 `project-audit` 流程完整跑一遍，验证复用效果。
> 项目：`zfile-dev/zfile`（真实网盘产品，10.9k stars，Java/Maven，默认 SQLite）
> 验证者：独立干净上下文 Agent；证据 `/tmp/agent-zfile-verification.json`、`/tmp/audit-zfile/`

## 静态结果（零改动复用）

| 项 | 结果 |
|---|---|
| Spoon 导出 | **1.6 秒**，445 类 / 1173 函数 |
| audit_entry | **1.2 秒**，1175 单元 / 5283 边 / 14 表 / 118 接口（exit 2=未查完，符合无 PRD/无字节码预期） |
| feature_map | **0.05 秒**，38 个控制器 / 18 个状态枚举 |
| SQLite 迁移 vs 实体 | 14 张表字段零漂移 |

## 运行时结果（SQLite 档，库/日志重定向到 /tmp）

- JDK21 构建 **419 秒**（老 Spring Boot 生态，冷构建慢）；启动 4 秒；57 个迁移
- 主流程全通：**安装 → 登录 → 建本地存储 → 目录/上传/浏览 → 直链/短链 → 分享 → 下载**
- 权限/安全机制生效：匿名访问控制、签名校验、分享过期（41034/41013）
- `~/.zfile-v4` 未被创建；`/tmp/zfile-verify`、`/tmp/zfile-run` 已清理；仓库未改

## 复用评估（真实成本）

| 资产 | 结论 |
|---|---|
| `spoon-export` / `audit_entry` / `feature_map` | **零改动**，直接可用 |
| `enforcement_report` | 能跑，但无 PRD/无规则文档时 **0 规则**——纯无文档模式用不上 |
| `prose_candidates` | 引用校验可用；但 DDL 原语是全局的，README 的逐表声明会产生**假差异**，需按表加 scope |
| 主流程 spec | 无现成 spec，手写 curl/断言约 **15 分钟**；安装向导 + 存储创建是项目特有步骤 |
| 报告模板 | 直接可用 |

**结论：静态三层（采集/功能地图/规则校验）零改动可复用；运行时需要 15 分钟级适配。**

## 发现（Agent 报告，代码已复核）

1. **高：文件操作权限切面只校验 `LINK`，其余动作空转。**
   `FileOperatorCheckAspect.annotationCheck`（约 56–60 行）只对 `LINK` 调 `linkActionCheck`，
   `SHORT_LINK` / `SHARE_LINK` 直接 `point.proceed()`。
   后果：匿名 guest 对**无权限存储**仍可创建分享并下载文件。
2. **高：分享范围只过滤根目录。**
   单文件分享可列出/下载同存储下的其他文件（如 `/docs/readme.md`），分享边界失效。

> 两条都以真实请求复现；证据在 `/tmp/agent-zfile-verification.json`。

## 这次验证证明了什么

- **流程可复用**：换项目后，采集/功能地图/接口清单在 2 秒内出结果，零代码修改。
- **运行时适配是“写 spec”，不是改工具**：安装/存储/分享这些项目特有步骤，15 分钟手写可补。
- **无 PRD 时**：功能地图 + 主流程 + 权限/分享不变量 仍能产出真实缺陷；但规则对账层（enforcement）需要文档输入。
- **独立 Agent 有效**：干净上下文独立跑完并给出代码级证据，可直接复核。
