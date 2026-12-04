# Bean 装配（pilot）

1 个 @Bean（有消费者 0，无消费者 1） / 配置类 2 个

> 无消费者 ≠ 死代码：可能由框架消费或运行期按名查找。

## io.swagger.v3.oas.models.OpenAPI
- 创建：`com.jiuyan.banquet.config.OpenApiConfig#banquetOpenAPI`（配置类 `com.jiuyan.banquet.config.OpenApiConfig`）
- 使用：仓库内无消费者：可能由框架消费，或用 ApplicationContext 运行期查找

## 配置类
- `com.jiuyan.banquet.config.OpenApiConfig`
- `com.jiuyan.banquet.config.WebConfig`

## 依赖注入（字段持有，21 个类 / 45 条）

- `ApiResponseAdvice` → `ZoneId`
- `SeedAssetInitializer` → `Logger`，`Path`
- `TraceContext` → `ThreadLocal`
- `TraceIdFilter` → `Logger`
- `CategoryController` → `CategoryService`（SVC_OP）
- `OrderController` → `OrderService`（SVC_OP）
- `PackageController` → `PackageService`（SVC_OP）
- `PackageTypeController` → `PackageTypeService`（SVC_OP）
- `ProductController` → `ProductService`（SVC_OP）
- `UploadController` → `UploadService`（SVC_OP）
- `BanquetOrder` → `BanquetPackage`，`JsonNode`，`JsonNode`，`OrderStatus`
- `PackageItem` → `BanquetPackage`，`Product`
- `Product` → `Category`
- `BusinessException` → `ErrorCode`，`HttpStatus`
- `GlobalExceptionHandler` → `Logger`，`ZoneId`
- `CategoryService` → `Logger`，`CategoryRepository`（REPO_OP），`ProductRepository`（REPO_OP）
- `OrderService` → `Logger`，`ZoneId`，`DateTimeFormatter`，`OrderRepository`（REPO_OP），`BanquetPackageRepository`（REPO_OP），`ProductRepository`（REPO_OP），`ObjectMapper`
- `PackageService` → `Logger`，`BanquetPackageRepository`（REPO_OP），`ProductRepository`（REPO_OP），`PackageTypeRepository`（REPO_OP）
- `PackageTypeService` → `Logger`，`PackageTypeRepository`（REPO_OP），`BanquetPackageRepository`（REPO_OP）
- `ProductService` → `Logger`，`ProductRepository`（REPO_OP），`CategoryRepository`（REPO_OP），`PackageItemRepository`（REPO_OP）
- `UploadService` → `Logger`，`Path`
