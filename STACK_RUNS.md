# 技术栈真实运行矩阵

口径：每个家族至少一个**真实开源项目**跑完整管线（Spoon 导出 → audit_entry）。
判定：① 期望家族必须出现在 data_access / external_calls / triggers 的 by_family；
② 必须有可审计的 Java 函数（0 函数 = 空跑，直接 FAIL）；③ 入口样本另设绑定数下界；
④ 给了文档的样本另设「文档业务判据」下界。全部 47 项 PASS。

注意：PASS 只代表**检测/绑定/文档判据采集**在真实代码上跑通，不代表业务审计结论完整 ——
绝大多数报告的业务层仍是 INCOMPLETE（缺 OpenAPI/人工不变量/运行时）。

复跑：`python3 tools/stack_runs.py`（产物 `/tmp/audits/stacks/`，结果 `/tmp/audits/stack_runs.json`）。

| 目标 | 项目 | Java 函数 | 入口绑定 | 文档判据 | 数据访问家族 | 跨系统家族 | 自运行家族 |
|---|---|---|---|---|---|---|---|

| spring-boot-jpa-jiuyan | jiuyan（生产） | 234 | 25 | 26 | file, spring_data | — | — |
| spring-boot-jpa-eladmin | eladmin（生产） | 1047 | 132 | 0 | file, jdbc, jpa, redis, spring_data | object_storage, ssh | async, quartz |
| spring-boot-mybatis-newbee | newbee-mall（生产） | 710 | 81 | 54 | mybatis | — | — |
| spring-boot-mybatis-ruoyi | RuoYi（生产） | 2485 | 304 | 0 | mybatis | — | executor, quartz, timer |
| jfinal-demo | jfinal/jfinal-demo | 135 | 0 | 0 | jfinal | — | — |
| quarkus-getting-started | quarkus-quickstarts/getting-started | 3 | 2 | 0 | — | — | — |
| nutz-mvc | nutzboot-demo-simple-mvc | 2 | 2 | 0 | — | — | — |
| nutz-dao | nutzboot-demo-simple-dao | 15 | 2 | 0 | nutz | — | — |
| solon-auth | solon-examples/demo3031-auth | 32 | 23 | 0 | — | — | — |
| spring-jdbc-guide | gs-relational-data-access | 6 | 0 | 0 | spring_jdbc | — | — |
| raw-jdbc-si-derby | si-samples/stored-procedures-derby | 15 | 0 | 0 | jdbc | — | — |
| mybatis-plus-quickstart | mybatis-plus-samples/quickstart | 1 | 0 | 0 | mybatis, mybatis_plus | — | — |
| jooq-biking2 | biking2（生产） | 244 | 28 | 0 | file, jooq, spring_data | websocket | listener, spring_scheduled |
| beetlsql | nutzboot-demo-simple-beetlsql | 9 | 4 | 0 | beetlsql, jdbc | — | — |
| mongodb-template | spring-data-examples/mongodb | 21 | 0 | 0 | mongo, spring_data | — | — |
| redis-jedis-nutzboot | nutzboot-demo-simple-redis | 3 | 2 | 0 | — | — | — |
| elasticsearch-example | spring-data-examples/elasticsearch | 2 | 0 | 0 | elasticsearch, spring_data | — | — |
| cassandra-guide | gs-accessing-data-cassandra | 11 | 0 | 0 | cassandra, spring_data | — | — |
| http-client-guide | gs-consuming-rest | 6 | 0 | 0 | — | http | — |
| feign-eureka | spring-cloud-samples/feign-eureka | 3 | 0 | 0 | — | http | — |
| dubbo-samples-annotation | dubbo-samples/annotation | 42 | 0 | 0 | — | rpc | — |
| kafka-sample | spring-kafka/sample-01 | 15 | 0 | 0 | mq | mq | listener |
| rabbitmq-guide | gs-messaging-rabbitmq | 9 | 0 | 0 | mq | mq | listener |
| rabbitmq-native-channel | nutzboot-demo-simple-rabbitmq | 3 | 0 | 0 | — | mq | — |
| websocket-guide | gs-messaging-stomp-websocket | 7 | 0 | 0 | — | websocket | — |
| ftp-commons-net | apache/commons-net | 1602 | 0 | 0 | — | ftp, socket | — |
| mail-xxl-job-admin | xxl-job/xxl-job-admin | 469 | 0 | 0 | mybatis | mail | — |
| ssh-sshj | sshj/examples | 14 | 0 | 0 | — | ftp, ssh | — |
| object-storage-minio | minio-aws3-storage-rest-api | 12 | 0 | 0 | — | object_storage | — |
| socket-dnsjava | dnsjava | 1495 | 0 | 0 | file | socket | — |
| grpc-examples | grpc-java/examples | 202 | 0 | 0 | — | rpc | — |
| thrift-nutzboot | nutzboot-demo-simple-thrift-server | 100 | 0 | 0 | — | — | — |
| rocketmq-producer | rocketmq-spring/produce-demo | 20 | 0 | 0 | mq | mq | — |
| jms-guide | gs-messaging-jms | 9 | 0 | 0 | mq | mq | listener |
| micronaut-sample | sample-micronaut-applications | 43 | 12 | 0 | — | — | — |
| struts-annotations | struts-examples/annotations | 19 | 0 | 0 | — | — | — |
| scheduled-guide | gs-scheduling-tasks | 2 | 0 | 0 | — | — | spring_scheduled |
| async-guide | gs-async-method | 6 | 0 | 0 | — | http | async |
| xxl-job-executor | xxl-job-executor-sample-springboot | 10 | 0 | 0 | — | — | xxl_job |
| elasticjob-example | elasticjob-example-springboot | 20 | 4 | 0 | spring_data | — | elastic_job |
| powerjob-worker-samples | powerjob-worker-samples | 38 | 0 | 0 | — | — | powerjob |
| shedlock-example | shedlock-example | 7 | 0 | 0 | spring_jdbc | — | shedlock, spring_scheduled |
| spring-batch-guide | gs-batch-processing | 10 | 0 | 0 | spring_jdbc | — | spring_batch |
| aituan-prd | aituan（文档+迁移+代码） | 6748 | 258 | 158 | spring_data, spring_jdbc | http, mail | spring_scheduled |
| question-bank-prd | question-bank-backend（PRD+SQL+代码） | 1027 | 74 | 3 | mybatis, mybatis_plus | object_storage | — |
| activity-platform-doc | activity-platform（库表设计+DDL+代码） | 141 | 0 | 0 | mybatis | — | — |
| newbee-api-prd | newbee-mall（API 文档） | 711 | 81 | 54 | mybatis | — | — |
## 文档/PRD 样本（第二批）

| 项目 | 权威输入 | 实测 |
|---|---|---|
| `PUAA-Team/aituan` | `docs/stage1/数据库表设计.md` + Flyway | 6748 函数 / 258 绑定 / 60 表 / **158 条文档判据** / 672 条不变量锚到真实表 |
| `midreamsheep/question-bank-backend` | `产品需求文档（PRD）.md` + `数据库表设计.md` + `docs/API.md` + `docs/sql/schema.sql` | 1027 函数 / 74 绑定 / 20 表 / 202 条判据（文档 3 条，其余 DDL/注解）/ 73 条锚表 |
| `caisl/activity-platform` | `04库表设计.md` + `activity-platform.sql` | 141 函数 / 0 绑定（纯引擎无 Web 层）/ 8 表 / 132 条 DDL 判据 / 文档 0（散文） |
| `newbee-mall` | `docs/API.md`（参数表） | **54 条 L2 参数规则**（必填/上限），此前为 0 |

## 本次新增能力

- **API 参数表/散文参数规则转录**：`| 参数名 | 类型 | 必填 | 说明 |` 与 `` `field`（可选，默认 X，最小 N）``
  → not_null / field_cmp / default；newbee 文档 0 → 54 条，qb 3 条。
- **DDL-only 项目不变量锚表**：无 JPA 实体时，用 DDL 表名+列名做实体；
  aituan 锚表从 0 → 672 条，qb 73 条。仍要求「表真实存在且字段是它的列」，防止伪造绑定。

## 规模说明（不吹）

- 生产系统 5 个：jiuyan、eladmin、newbee-mall、RuoYi、biking2；文档样本 3 个（aituan/qb/caisl）。
- 其余为框架官方示例/示例模块或库本身（commons-net 44k 行、dnsjava 40k 行是库代码）。
- 本矩阵证明「每个家族在真实代码上能被检出」，不证明「复杂业务系统全量审计通过」。

## 运行中发现并修复的通用缺陷

1. MyBatis 家族整体漏检 → 认 @Mapper/@MapperScan。
2. 普通 *Mapper 误判 MyBatis-Plus → 收紧到 BaseMapper/IService。
3. Quartz JobBuilder 误判 Spring Batch → 限定 org.springframework.batch 包。
4. Elasticsearch 新客户端漏检 → ElasticsearchOperations/ElasticsearchClient。
5. Redis 原生 Jedis 漏检。
6. AMQP 原生 Channel 漏检 → Channel#basicPublish。
7. WebSocket 声明式接线漏检 → WebSocketMessageBrokerConfigurer/@EnableWebSocket*。
8. 编程式监听器漏检 → SimpleMessageListenerContainer#setMessageListener。
9. Spring Batch 触发漏检 → JobBuilder/StepBuilder。
10. Micronaut 入口漏检 → @Controller 基路径 + @Get/@Post 语义。
11. Spoon 导出器盲区 → 匿名 new TimerTask(){} 与嵌套类型。
12. 空跑护栏 → 0 个 Java 函数的模块直接 FAIL（struts-basic 实测）。
13. 字段表 PRD 转录 → 枚举/上限绑定到 表.字段（aituan 实测 158 条）。
14. DDL-only 项目的类层被跳过（mig 与 entity 的 AND 条件）。
15. --migrations 传目录被当成文件、取 parent 后找不到 SQL。
16. DDL-only 项目不变量锚不上表（只认 JPA 实体）→ DDL 表名兜底。

## 已知缺口（未冒充支持）

- JFinal：路由在 Routes 配置、表名是 Db.save("table", …) 参数 → 入口绑定与写表仍为 0。
- Struts：annotations 模块已审计 19 个函数，但 @Action 路由未进入口契约 → 绑定 0。
- Dubbo provider：@DubboService 方法未建模为 RPC 入口，仅 SVC_OP；consumer 侧 @DubboReference 已识别。
- Thrift：示例只有服务端，无客户端调用证据（rpc 家族由 Dubbo/gRPC 覆盖）。
- PRD 覆盖：散文规则仍大量未转录（aituan 89 条、qb 62 条）；跨字段业务口径 0 条（文档未写，需人工 --invariants）。
- 业务层：没有运行时/OpenAPI/人工不变量时，文档规则只能证明「声明存在」，不能证明「实现正确」。
