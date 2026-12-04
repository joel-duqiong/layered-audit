# litemall 运行时验证：正例控制 + 1 处文档不一致

目的：换一个**真实电商项目**（linlinjava/litemall，非课程 demo）验证方法——
既看它能不能发现问题，也看它会不会**乱报**。

## 环境

- 代码：`linlinjava/litemall`（Spring Boot 多模块，`litemall-all` 可执行 jar）
- 数据库：MySQL 8.0 容器（官方 5.7 镜像无 arm64 manifest），导入
  `litemall_schema.sql` / `litemall_table.sql` / `litemall_data.sql`（239 件商品）
- 端口：18081；运行 25 秒内可响应
- 结束后：应用停止、容器删除、运行产生的 `logs/`、`storage/` 已清理

## 文档规则与实测

文档：`doc/api.md:60-67`
- `order` 只能是 `desc` 或 `asc`
- `sort` 例如 `add_time` 或 `id`
- `page` 从 1 开始；四个参数可选，后端应设默认值

| 探针 | 文档期望 | 实测 | 结论 |
|---|---|---|---|
| `order=desc` | 接受 | 200 / errno 0 | 符合 |
| `order=bad` | 拒绝 | 200 / errno 402「排序类型不支持」 | **落实** |
| `sort=add_time` | 接受 | 200 / errno 0 | 符合 |
| `sort=bad` | 拒绝 | 200 / errno 402「排序字段不支持」 | **落实** |
| `page=0` / `page=-3` | 从 1 开始 | 返回 `page=1` | 符合（被纠正到 1） |
| 不传参数 | 后端设默认 | `page=1`，`total=238` | 符合 |
| **`sort=id`** | 文档示例允许 | **errno 402「排序字段不支持」** | **文档与实现不一致** |
| `sort=retail_price` / `name` | 文档未提 | 接受 | 代码比文档宽 |

代码证据：`litemall-wx-api/.../WxGoodsController.java:256-259`
（`@Sort(accepts={"add_time","retail_price","name"})`、`@Order`、默认 page=1/limit=10）。

## 结论

1. **正例成立**：`order` 枚举、`sort` 白名单、`page` 起点/默认值都被代码真正落实，
   方法在真实项目上**没有制造假问题**。
2. **1 处文档不一致**：文档把 `id` 写成 `sort` 的示例，但接口拒绝 `id`；
   同时接受文档未列的 `retail_price`、`name`。属于文档精度问题（低严重度），
   但联调时按文档写 `sort=id` 会直接失败。

## 限制

- 只覆盖商品列表一个接口；未验证登录、购物车、下单、支付。
- 用 MySQL 8 替代文档所述 5.7；未验证 5.7 差异。
- 接口用 HTTP 200 + errno 402 表达参数错误，属项目约定，不判缺陷。

## 复现

```bash
docker run -d --name litemall-probe-mysql -e MYSQL_ROOT_PASSWORD=root123 \
  -p 13306:3306 mysql:8.0 --character-set-server=utf8mb4 \
  --collation-server=utf8mb4_unicode_ci --default-authentication-plugin=mysql_native_password --sql-mode=
docker exec -i litemall-probe-mysql mysql -uroot -proot123 < litemall-db/sql/litemall_schema.sql
docker exec -i litemall-probe-mysql mysql -uroot -proot123 litemall < litemall-db/sql/litemall_table.sql
docker exec -i litemall-probe-mysql mysql -uroot -proot123 litemall < litemall-db/sql/litemall_data.sql
mvn -q -pl litemall-all -am -DskipTests package
java -jar litemall-all/target/litemall-all-0.1.0-exec.jar --server.port=18081 \
  "--spring.datasource.druid.url=jdbc:mysql://127.0.0.1:13306/litemall?useUnicode=true&characterEncoding=UTF-8&serverTimezone=Asia/Shanghai&allowPublicKeyRetrieval=true&useSSL=false" \
  --spring.datasource.druid.username=litemall --spring.datasource.druid.password=litemall123456
curl 'http://127.0.0.1:18081/wx/goods/list?page=1&limit=2&sort=id'
```
