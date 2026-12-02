# 技术栈支持矩阵

> 由代码里的家族表直接生成（`python3 tools/support_matrix.py`），不是手写清单。
> 原则：宁可多收（误判为某层，由覆盖自检暴露），不可漏收（整层归零、静默失效）。

## 分层命名

- **http_entry**：Controller / ControllerImpl / Resource / Endpoint / Action / Servlet
- **service**：Service / ServiceImpl / Manager / ManagerImpl / Provider / ProviderImpl / Biz / BizImpl / Facade / FacadeImpl / UseCase / UseCaseImpl / AppService
- **repository**：Repository / RepositoryImpl / Mapper / Dao / DAO / Store / StoreImpl / Gateway / GatewayImpl
- **component**：Initializer / Filter / Interceptor / Advice / Handler / Config / Configuration / Listener / Aspect / Job / Task / Scheduler / Runner / Validator / Factory / Resolver / Mapper / Application / Helper / Utils / Support / Converter / Assembler / Adapter / Client / Producer / Consumer
- 仅接口才算数据层：Mapper / Dao / DAO

## 数据访问家族

| 家族 | 规则数 |
|---|---|
| beetlsql | 1 |
| cassandra | 1 |
| elasticsearch | 3 |
| file | 2 |
| jdbc | 3 |
| jfinal | 1 |
| jooq | 2 |
| jpa | 3 |
| mongo | 3 |
| mq | 1 |
| mybatis | 2 |
| mybatis_plus | 2 |
| nutz | 1 |
| redis | 3 |
| spring_data | 3 |
| spring_jdbc | 2 |

## 跨系统家族

| 家族 | 规则数 |
|---|---|
| ftp | 1 |
| http | 2 |
| mail | 1 |
| mq | 1 |
| object_storage | 1 |
| rpc | 1 |
| socket | 2 |
| ssh | 1 |
| websocket | 1 |

## 自运行任务家族

| 家族 | 入口数 |
|---|---|
| async | 1 |
| elastic_job | 3 |
| listener | 6 |
| powerjob | 3 |
| quartz | 3 |
| shedlock | 1 |
| spring_batch | 3 |
| spring_scheduled | 1 |
| timer | 1 |
| xxl_job | 1 |

## 怎么验证

```bash
python3 -m pytest pilot/tests/test_stack_zoo.py -q   # 每个家族一条可执行断言
python3 tools/conformance.py                        # 四个真实仓库端到端
```
