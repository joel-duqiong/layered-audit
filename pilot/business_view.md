# 业务视图（backend）

**7 个业务域 / 25 条已绑定流程 / 169 个步骤 / 0 个未绑定端点**

> 步骤顺序 = BFS 层数，非源码调用顺序。使命为 unknown 的只列证据。

## 域：商品  `ProductController`
（名称来源：controller @Tag）

### 流程 PUT /api/products/{id}
处理器 `com.jiuyan.banquet.controller.ProductController#update`　文件 `src/main/java/com/jiuyan/banquet/controller/ProductController.java`
入参：java.lang.Long, com.jiuyan.banquet.dto.UpdateProductRequest
端点级缺陷：INTERNAL_LEAK

- [第0层] `ProductController#update`  — com/jiuyan/banquet/controller/ProductController.java:55
    - 目的（confirmed_test）：编辑商品
    - 另有 10 条仅数据流到达（不证明执行）
- [第1层] `ProductService#update`  — com/jiuyan/banquet/service/ProductService.java:68
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `ProductMapper#toResponse`  — com/jiuyan/banquet/mapper/ProductMapper.java:12
    - 目的未证实（证据档：naming_hint）
- [第2层] `ProductRepository#save`  — src/main/java/com/jiuyan/banquet/repository/ProductRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:products`
- [第2层] `ProductService#apply`  — com/jiuyan/banquet/service/ProductService.java:114
    - 目的未证实（证据档：naming_hint）
    - 规则 3 条已证明执行：`products.chk_products_price_cent` @ com/jiuyan/banquet/service/ProductService.java:116；`products.price_cent.not_null` @ com/jiuyan/banquet/service/ProductService.java:116；`AGENTS:281.price_cent.products` @ com/jiuyan/banquet/service/ProductService.java:116
    - 另有 13 条仅数据流到达（不证明执行）
- [第2层] `ProductService#findCategory`  — com/jiuyan/banquet/service/ProductService.java:109
    - 目的未证实（证据档：naming_hint）
- [第2层] `ProductService#findProduct`  — com/jiuyan/banquet/service/ProductService.java:104
    - 目的未证实（证据档：confirmed_annotation）
- [第3层] `CategoryRepository#findById`  — src/main/java/com/jiuyan/banquet/repository/CategoryRepository.java
    - 目的未证实（证据档：unknown）
    - 读 `table:categories`
- [第3层] `ProductRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/ProductRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:products`

### 流程 DELETE /api/products/{id}
处理器 `com.jiuyan.banquet.controller.ProductController#delete`　文件 `src/main/java/com/jiuyan/banquet/controller/ProductController.java`
入参：java.lang.Long

- [第0层] `ProductController#delete`  — com/jiuyan/banquet/controller/ProductController.java:67
    - 目的（confirmed_test）：删除商品
- [第1层] `ProductService#delete`  — com/jiuyan/banquet/service/ProductService.java:91
    - 目的未证实（证据档：confirmed_annotation）
    - 另有 4 条仅数据流到达（不证明执行）
- [第2层] `ProductMapper#toResponse`  — com/jiuyan/banquet/mapper/ProductMapper.java:12
    - 目的未证实（证据档：naming_hint）
- [第2层] `PackageItemRepository#existsNonDeletedPackageReferenceByProductId`  — com/jiuyan/banquet/repository/PackageItemRepository.java:19
    - 目的未证实（证据档：unknown）
    - 读 `table:package_items`
- [第2层] `ProductRepository#save`  — src/main/java/com/jiuyan/banquet/repository/ProductRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:products`
- [第2层] `ProductService#findProduct`  — com/jiuyan/banquet/service/ProductService.java:104
    - 目的未证实（证据档：confirmed_annotation）
- [第3层] `ProductRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/ProductRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:products`

### 流程 GET /api/products
处理器 `com.jiuyan.banquet.controller.ProductController#list`　文件 `src/main/java/com/jiuyan/banquet/controller/ProductController.java`
入参：java.lang.String, java.lang.Long, java.lang.Boolean, int, int

- [第0层] `ProductController#list`  — com/jiuyan/banquet/controller/ProductController.java:37
    - 目的（confirmed_test）：商品列表
- [第1层] `ProductService#list`  — com/jiuyan/banquet/service/ProductService.java:47
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `ProductRepository#findAll`  — src/main/java/com/jiuyan/banquet/repository/ProductRepository.java
    - 目的未证实（证据档：unknown）
    - 读 `table:products`
- [第2层] `ProductService#normalizePage`  — com/jiuyan/banquet/service/ProductService.java:148
    - 目的未证实（证据档：naming_hint）
- [第2层] `ProductService#normalizePageSize`  — com/jiuyan/banquet/service/ProductService.java:152
    - 目的未证实（证据档：naming_hint）
- [第2层] `ProductService#productSpec`  — com/jiuyan/banquet/service/ProductService.java:128
    - 目的未证实（证据档：unknown）

### 流程 POST /api/products
处理器 `com.jiuyan.banquet.controller.ProductController#create`　文件 `src/main/java/com/jiuyan/banquet/controller/ProductController.java`
入参：com.jiuyan.banquet.dto.CreateProductRequest
端点级缺陷：INTERNAL_LEAK

- [第0层] `ProductController#create`  — com/jiuyan/banquet/controller/ProductController.java:49
    - 目的（confirmed_test）：新增商品
    - 另有 10 条仅数据流到达（不证明执行）
- [第1层] `ProductService#create`  — com/jiuyan/banquet/service/ProductService.java:57
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `ProductMapper#toResponse`  — com/jiuyan/banquet/mapper/ProductMapper.java:12
    - 目的未证实（证据档：naming_hint）
- [第2层] `ProductRepository#save`  — src/main/java/com/jiuyan/banquet/repository/ProductRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:products`
- [第2层] `ProductService#apply`  — com/jiuyan/banquet/service/ProductService.java:114
    - 目的未证实（证据档：naming_hint）
    - 规则 3 条已证明执行：`products.chk_products_price_cent` @ com/jiuyan/banquet/service/ProductService.java:116；`products.price_cent.not_null` @ com/jiuyan/banquet/service/ProductService.java:116；`AGENTS:281.price_cent.products` @ com/jiuyan/banquet/service/ProductService.java:116
    - 另有 13 条仅数据流到达（不证明执行）
- [第2层] `ProductService#findCategory`  — com/jiuyan/banquet/service/ProductService.java:109
    - 目的未证实（证据档：naming_hint）
- [第3层] `CategoryRepository#findById`  — src/main/java/com/jiuyan/banquet/repository/CategoryRepository.java
    - 目的未证实（证据档：unknown）
    - 读 `table:categories`

### 流程 PATCH /api/products/{id}/status
处理器 `com.jiuyan.banquet.controller.ProductController#updateStatus`　文件 `src/main/java/com/jiuyan/banquet/controller/ProductController.java`
入参：java.lang.Long, com.jiuyan.banquet.dto.StatusRequest
端点级缺陷：INTERNAL_LEAK

- [第0层] `ProductController#updateStatus`  — com/jiuyan/banquet/controller/ProductController.java:61
    - 目的（confirmed_test）：修改商品上架状态
    - 另有 2 条仅数据流到达（不证明执行）
- [第1层] `ProductService#updateStatus`  — com/jiuyan/banquet/service/ProductService.java:79
    - 目的未证实（证据档：confirmed_annotation）
    - 另有 2 条仅数据流到达（不证明执行）
- [第2层] `ProductMapper#toResponse`  — com/jiuyan/banquet/mapper/ProductMapper.java:12
    - 目的未证实（证据档：naming_hint）
- [第2层] `PackageItemRepository#existsByProductId`  — com/jiuyan/banquet/repository/PackageItemRepository.java:11
    - 目的未证实（证据档：unknown）
    - 读 `table:package_items`
- [第2层] `ProductRepository#save`  — src/main/java/com/jiuyan/banquet/repository/ProductRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:products`
- [第2层] `ProductService#findProduct`  — com/jiuyan/banquet/service/ProductService.java:104
    - 目的未证实（证据档：confirmed_annotation）
- [第3层] `ProductRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/ProductRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:products`

## 域：套餐  `PackageController`
（名称来源：controller @Tag）

### 流程 GET /api/packages/{id}
处理器 `com.jiuyan.banquet.controller.PackageController#get`　文件 `src/main/java/com/jiuyan/banquet/controller/PackageController.java`
入参：java.lang.Long

- [第0层] `PackageController#get`  — com/jiuyan/banquet/controller/PackageController.java:49
    - 目的（confirmed_test）：套餐详情
- [第1层] `PackageService#get`  — com/jiuyan/banquet/service/PackageService.java:62
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `PackageMapper#toResponse`  — com/jiuyan/banquet/mapper/PackageMapper.java:17
    - 目的未证实（证据档：naming_hint）
- [第2层] `PackageService#findPackage`  — com/jiuyan/banquet/service/PackageService.java:108
    - 目的未证实（证据档：confirmed_annotation）
    - 缺陷 `JAVA-SERVICE-EXPOSES-JPA-ENTITY` [MEDIUM] service 层把 JPA 实体当 public API 返回：调用方能绕过全部业务校验直接改实体
- [第3层] `BanquetPackageRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/BanquetPackageRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:packages`

### 流程 PUT /api/packages/{id}
处理器 `com.jiuyan.banquet.controller.PackageController#update`　文件 `src/main/java/com/jiuyan/banquet/controller/PackageController.java`
入参：java.lang.Long, com.jiuyan.banquet.dto.UpdatePackageRequest
端点级缺陷：INTERNAL_LEAK

- [第0层] `PackageController#update`  — com/jiuyan/banquet/controller/PackageController.java:61
    - 目的（confirmed_test）：编辑套餐
    - 另有 16 条仅数据流到达（不证明执行）
- [第1层] `PackageService#update`  — com/jiuyan/banquet/service/PackageService.java:78
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `PackageMapper#toResponse`  — com/jiuyan/banquet/mapper/PackageMapper.java:17
    - 目的未证实（证据档：naming_hint）
- [第2层] `BanquetPackageRepository#save`  — src/main/java/com/jiuyan/banquet/repository/BanquetPackageRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:packages`
- [第2层] `PackageService#applyBase`  — com/jiuyan/banquet/service/PackageService.java:113
    - 目的未证实（证据档：naming_hint）
    - 规则 3 条已证明执行：`packages.chk_packages_price_cent` @ com/jiuyan/banquet/service/PackageService.java:115；`packages.price_cent.not_null` @ com/jiuyan/banquet/service/PackageService.java:115；`AGENTS:281.price_cent.packages` @ com/jiuyan/banquet/service/PackageService.java:115
    - 另有 12 条仅数据流到达（不证明执行）
- [第2层] `PackageService#applyItems`  — com/jiuyan/banquet/service/PackageService.java:129
    - 目的未证实（证据档：naming_hint）
    - 另有 3 条仅数据流到达（不证明执行）
- [第2层] `PackageService#findPackage`  — com/jiuyan/banquet/service/PackageService.java:108
    - 目的未证实（证据档：confirmed_annotation）
    - 缺陷 `JAVA-SERVICE-EXPOSES-JPA-ENTITY` [MEDIUM] service 层把 JPA 实体当 public API 返回：调用方能绕过全部业务校验直接改实体
- [第3层] `PackageTypeRepository#findByNameAndIsDeletedFalse`  — com/jiuyan/banquet/repository/PackageTypeRepository.java:13
    - 目的未证实（证据档：naming_hint）
    - 读 `table:package_types`
- [第3层] `PackageService#findProduct`  — com/jiuyan/banquet/service/PackageService.java:162
    - 目的未证实（证据档：naming_hint）
- [第3层] `PackageService#normalizeItems`  — com/jiuyan/banquet/service/PackageService.java:151
    - 目的未证实（证据档：naming_hint）
- [第3层] `BanquetPackageRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/BanquetPackageRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:packages`
- [第4层] `ProductRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/ProductRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:products`

### 流程 DELETE /api/packages/{id}
处理器 `com.jiuyan.banquet.controller.PackageController#delete`　文件 `src/main/java/com/jiuyan/banquet/controller/PackageController.java`
入参：java.lang.Long

- [第0层] `PackageController#delete`  — com/jiuyan/banquet/controller/PackageController.java:73
    - 目的（confirmed_test）：删除套餐
- [第1层] `PackageService#delete`  — com/jiuyan/banquet/service/PackageService.java:98
    - 目的未证实（证据档：confirmed_annotation）
    - 另有 4 条仅数据流到达（不证明执行）
- [第2层] `PackageMapper#toResponse`  — com/jiuyan/banquet/mapper/PackageMapper.java:17
    - 目的未证实（证据档：naming_hint）
- [第2层] `BanquetPackageRepository#save`  — src/main/java/com/jiuyan/banquet/repository/BanquetPackageRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:packages`
- [第2层] `PackageService#findPackage`  — com/jiuyan/banquet/service/PackageService.java:108
    - 目的未证实（证据档：confirmed_annotation）
    - 缺陷 `JAVA-SERVICE-EXPOSES-JPA-ENTITY` [MEDIUM] service 层把 JPA 实体当 public API 返回：调用方能绕过全部业务校验直接改实体
- [第3层] `BanquetPackageRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/BanquetPackageRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:packages`

### 流程 GET /api/packages
处理器 `com.jiuyan.banquet.controller.PackageController#list`　文件 `src/main/java/com/jiuyan/banquet/controller/PackageController.java`
入参：java.lang.String, java.lang.String, java.lang.Boolean, int, int
端点级缺陷：SVC-ORM-N-PLUS-ONE-PACKAGE-LIST

- [第0层] `PackageController#list`  — com/jiuyan/banquet/controller/PackageController.java:37
    - 目的（confirmed_test）：套餐列表
- [第1层] `PackageService#list`  — com/jiuyan/banquet/service/PackageService.java:52
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `BanquetPackageRepository#findAll`  — src/main/java/com/jiuyan/banquet/repository/BanquetPackageRepository.java
    - 目的未证实（证据档：unknown）
    - 读 `table:packages`
- [第2层] `PackageService#normalizePage`  — com/jiuyan/banquet/service/PackageService.java:184
    - 目的未证实（证据档：naming_hint）
    - 缺陷 `JAVA-ASPECT-SELF-INVOCATION-BYPASS` [MEDIUM] 同类内部直接调用被切面标注的方法 → 绕过 Spring 代理，切面语义不生效
- [第2层] `PackageService#normalizePageSize`  — com/jiuyan/banquet/service/PackageService.java:188
    - 目的未证实（证据档：naming_hint）
    - 缺陷 `JAVA-ASPECT-SELF-INVOCATION-BYPASS` [MEDIUM] 同类内部直接调用被切面标注的方法 → 绕过 Spring 代理，切面语义不生效
- [第2层] `PackageService#packageSpec`  — com/jiuyan/banquet/service/PackageService.java:167
    - 目的未证实（证据档：unknown）

### 流程 POST /api/packages
处理器 `com.jiuyan.banquet.controller.PackageController#create`　文件 `src/main/java/com/jiuyan/banquet/controller/PackageController.java`
入参：com.jiuyan.banquet.dto.CreatePackageRequest
端点级缺陷：INTERNAL_LEAK

- [第0层] `PackageController#create`  — com/jiuyan/banquet/controller/PackageController.java:55
    - 目的（confirmed_test）：新增套餐
    - 另有 16 条仅数据流到达（不证明执行）
- [第1层] `PackageService#create`  — com/jiuyan/banquet/service/PackageService.java:67
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `PackageMapper#toResponse`  — com/jiuyan/banquet/mapper/PackageMapper.java:17
    - 目的未证实（证据档：naming_hint）
- [第2层] `BanquetPackageRepository#save`  — src/main/java/com/jiuyan/banquet/repository/BanquetPackageRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:packages`
- [第2层] `PackageService#applyBase`  — com/jiuyan/banquet/service/PackageService.java:113
    - 目的未证实（证据档：naming_hint）
    - 规则 3 条已证明执行：`packages.chk_packages_price_cent` @ com/jiuyan/banquet/service/PackageService.java:115；`packages.price_cent.not_null` @ com/jiuyan/banquet/service/PackageService.java:115；`AGENTS:281.price_cent.packages` @ com/jiuyan/banquet/service/PackageService.java:115
    - 另有 12 条仅数据流到达（不证明执行）
- [第2层] `PackageService#applyItems`  — com/jiuyan/banquet/service/PackageService.java:129
    - 目的未证实（证据档：naming_hint）
    - 另有 3 条仅数据流到达（不证明执行）
- [第3层] `PackageTypeRepository#findByNameAndIsDeletedFalse`  — com/jiuyan/banquet/repository/PackageTypeRepository.java:13
    - 目的未证实（证据档：naming_hint）
    - 读 `table:package_types`
- [第3层] `PackageService#findProduct`  — com/jiuyan/banquet/service/PackageService.java:162
    - 目的未证实（证据档：naming_hint）
- [第3层] `PackageService#normalizeItems`  — com/jiuyan/banquet/service/PackageService.java:151
    - 目的未证实（证据档：naming_hint）
- [第4层] `ProductRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/ProductRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:products`

### 流程 PATCH /api/packages/{id}/status
处理器 `com.jiuyan.banquet.controller.PackageController#updateStatus`　文件 `src/main/java/com/jiuyan/banquet/controller/PackageController.java`
入参：java.lang.Long, com.jiuyan.banquet.dto.StatusRequest
端点级缺陷：INTERNAL_LEAK, RECORDING_COVERAGE_GAP

- [第0层] `PackageController#updateStatus`  — com/jiuyan/banquet/controller/PackageController.java:67
    - 目的（confirmed_test）：修改套餐上架状态
    - 另有 2 条仅数据流到达（不证明执行）
- [第1层] `PackageService#updateStatus`  — com/jiuyan/banquet/service/PackageService.java:89
    - 目的未证实（证据档：confirmed_annotation）
    - 另有 2 条仅数据流到达（不证明执行）
- [第2层] `PackageMapper#toResponse`  — com/jiuyan/banquet/mapper/PackageMapper.java:17
    - 目的未证实（证据档：naming_hint）
- [第2层] `BanquetPackageRepository#save`  — src/main/java/com/jiuyan/banquet/repository/BanquetPackageRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:packages`
- [第2层] `PackageService#findPackage`  — com/jiuyan/banquet/service/PackageService.java:108
    - 目的未证实（证据档：confirmed_annotation）
    - 缺陷 `JAVA-SERVICE-EXPOSES-JPA-ENTITY` [MEDIUM] service 层把 JPA 实体当 public API 返回：调用方能绕过全部业务校验直接改实体
- [第3层] `BanquetPackageRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/BanquetPackageRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:packages`

## 域：订单  `OrderController`
（名称来源：controller @Tag）

### 流程 GET /api/orders/{id}
处理器 `com.jiuyan.banquet.controller.OrderController#get`　文件 `src/main/java/com/jiuyan/banquet/controller/OrderController.java`
入参：java.lang.Long

- [第0层] `OrderController#get`  — com/jiuyan/banquet/controller/OrderController.java:48
    - 目的（confirmed_test）：订单详情
- [第1层] `OrderService#get`  — com/jiuyan/banquet/service/OrderService.java:81
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `OrderMapper#toResponse`  — com/jiuyan/banquet/mapper/OrderMapper.java:11
    - 目的未证实（证据档：naming_hint）
- [第2层] `OrderService#findOrder`  — com/jiuyan/banquet/service/OrderService.java:239
    - 目的未证实（证据档：naming_hint）
- [第3层] `OrderRepository#findById`  — src/main/java/com/jiuyan/banquet/repository/OrderRepository.java
    - 目的未证实（证据档：unknown）
    - 读 `table:orders`

### 流程 PUT /api/orders/{id}
处理器 `com.jiuyan.banquet.controller.OrderController#update`　文件 `src/main/java/com/jiuyan/banquet/controller/OrderController.java`
入参：java.lang.Long, com.jiuyan.banquet.dto.UpdateOrderRequest
端点级缺陷：SVC-CONCURRENT-WRITE-LOST-UPDATE, SVC-FAILED-WRITE-LEAVES-NO-PARTIAL-STATE

- [第0层] `OrderController#update`  — com/jiuyan/banquet/controller/OrderController.java:60
    - 目的（confirmed_test）：编辑订单
    - 另有 43 条仅数据流到达（不证明执行）
- [第1层] `OrderService#update`  — com/jiuyan/banquet/service/OrderService.java:99
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `OrderMapper#toResponse`  — com/jiuyan/banquet/mapper/OrderMapper.java:11
    - 目的未证实（证据档：naming_hint）
- [第2层] `OrderRepository#save`  — src/main/java/com/jiuyan/banquet/repository/OrderRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:orders`
- [第2层] `OrderService#apply`  — com/jiuyan/banquet/service/OrderService.java:119
    - 目的未证实（证据档：naming_hint）
    - 规则 5 条已证明执行：`orders.chk_orders_deposit_cent` @ com/jiuyan/banquet/service/OrderService.java:124；`orders.chk_orders_plan_total_cent` @ com/jiuyan/banquet/service/OrderService.java:124；`orders.deposit_cent.not_null` @ com/jiuyan/banquet/service/OrderService.java:124
    - 另有 29 条仅数据流到达（不证明执行）
    - 缺陷 `FN-APPLY-AMOUNT-INVARIANTS` [MEDIUM] apply 的金额/状态不变量只查了 >= 0：定金可以大于套餐总价，状态与预订时间可为空
    - 缺陷 `FN-APPLY-NULL-CONTRACT` [MEDIUM] apply 直接对入参 .trim()：空值触发 NPE（500）而不是业务异常（422）
- [第2层] `OrderService#findOrder`  — com/jiuyan/banquet/service/OrderService.java:239
    - 目的未证实（证据档：naming_hint）
- [第3层] `BanquetPackageRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/BanquetPackageRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:packages`
- [第3层] `OrderService#buildAddedItemsSnapshot`  — com/jiuyan/banquet/service/OrderService.java:185
    - 目的未证实（证据档：naming_hint）
- [第3层] `OrderService#buildPackageSnapshot`  — com/jiuyan/banquet/service/OrderService.java:159
    - 目的未证实（证据档：naming_hint）
    - 缺陷 `FN-SNAPSHOT-SEMANTICS` [HIGH] 订单快照：明细归属不校验，空明细静默回退成套餐默认明细
- [第3层] `OrderService#resolveFinalPrice`  — com/jiuyan/banquet/service/OrderService.java:149
    - 目的未证实（证据档：naming_hint）
- [第3层] `OrderRepository#findById`  — src/main/java/com/jiuyan/banquet/repository/OrderRepository.java
    - 目的未证实（证据档：unknown）
    - 读 `table:orders`
- [第4层] `OrderService#findProduct`  — com/jiuyan/banquet/service/OrderService.java:234
    - 目的未证实（证据档：naming_hint）
- [第4层] `OrderService#normalizeAddedItems`  — com/jiuyan/banquet/service/OrderService.java:223
    - 目的未证实（证据档：naming_hint）
    - 缺陷 `FN-ITEM-QUANTITY-NOVALIDATION` [MEDIUM] 明细归一化只查重复，不查 productId/quantity：数量可为空、为 0、为负
- [第4层] `OrderService#productSnapshot`  — com/jiuyan/banquet/service/OrderService.java:200
    - 目的未证实（证据档：unknown）
- [第4层] `OrderService#normalizePackageItems`  — com/jiuyan/banquet/service/OrderService.java:212
    - 目的未证实（证据档：naming_hint）
    - 缺陷 `FN-SNAPSHOT-SEMANTICS` [HIGH] 订单快照：明细归属不校验，空明细静默回退成套餐默认明细
    - 缺陷 `FN-ITEM-QUANTITY-NOVALIDATION` [MEDIUM] 明细归一化只查重复，不查 productId/quantity：数量可为空、为 0、为负
- [第5层] `ProductRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/ProductRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:products`

### 流程 GET /api/orders
处理器 `com.jiuyan.banquet.controller.OrderController#list`　文件 `src/main/java/com/jiuyan/banquet/controller/OrderController.java`
入参：java.lang.String, java.lang.String, java.lang.String, int, int

- [第0层] `OrderController#list`  — com/jiuyan/banquet/controller/OrderController.java:36
    - 目的（confirmed_test）：订单列表
- [第1层] `OrderService#list`  — com/jiuyan/banquet/service/OrderService.java:69
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `OrderRepository#findAll`  — src/main/java/com/jiuyan/banquet/repository/OrderRepository.java
    - 目的未证实（证据档：unknown）
    - 读 `table:orders`
- [第2层] `OrderService#normalizePage`  — com/jiuyan/banquet/service/OrderService.java:314
    - 目的未证实（证据档：naming_hint）
- [第2层] `OrderService#normalizePageSize`  — com/jiuyan/banquet/service/OrderService.java:318
    - 目的未证实（证据档：naming_hint）
- [第2层] `OrderService#orderSpec`  — com/jiuyan/banquet/service/OrderService.java:292
    - 目的未证实（证据档：unknown）
- [第2层] `OrderService#parseDateScope`  — com/jiuyan/banquet/service/OrderService.java:266
    - 目的未证实（证据档：unknown）
- [第2层] `OrderService#parseStatus`  — com/jiuyan/banquet/service/OrderService.java:255
    - 目的未证实（证据档：unknown）

### 流程 POST /api/orders
处理器 `com.jiuyan.banquet.controller.OrderController#create`　文件 `src/main/java/com/jiuyan/banquet/controller/OrderController.java`
入参：com.jiuyan.banquet.dto.CreateOrderRequest
端点级缺陷：PACKAGE_ITEM_NOT_VALIDATED, PACKAGE_QUANTITY_NOT_VALIDATED, UNKNOWN_FIELD_SILENT_DROP, BI-NOT-FINAL-PRICE-AMOUNT-EQ-PLAN, SVC-ORM-N-PLUS-ONE-ORDER-ITEMS

- [第0层] `OrderController#create`  — com/jiuyan/banquet/controller/OrderController.java:54
    - 目的（confirmed_test）：生成订单
    - 另有 43 条仅数据流到达（不证明执行）
- [第1层] `OrderService#create`  — com/jiuyan/banquet/service/OrderService.java:86
    - 目的未证实（证据档：confirmed_annotation）
    - 另有 3 条仅数据流到达（不证明执行）
    - 缺陷 `FN-APPLY-NULL-CONTRACT` [MEDIUM] apply 直接对入参 .trim()：空值触发 NPE（500）而不是业务异常（422）
- [第2层] `OrderMapper#toResponse`  — com/jiuyan/banquet/mapper/OrderMapper.java:11
    - 目的未证实（证据档：naming_hint）
- [第2层] `OrderRepository#save`  — src/main/java/com/jiuyan/banquet/repository/OrderRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:orders`
- [第2层] `OrderService#apply`  — com/jiuyan/banquet/service/OrderService.java:119
    - 目的未证实（证据档：naming_hint）
    - 规则 5 条已证明执行：`orders.chk_orders_deposit_cent` @ com/jiuyan/banquet/service/OrderService.java:124；`orders.chk_orders_plan_total_cent` @ com/jiuyan/banquet/service/OrderService.java:124；`orders.deposit_cent.not_null` @ com/jiuyan/banquet/service/OrderService.java:124
    - 另有 29 条仅数据流到达（不证明执行）
    - 缺陷 `FN-APPLY-AMOUNT-INVARIANTS` [MEDIUM] apply 的金额/状态不变量只查了 >= 0：定金可以大于套餐总价，状态与预订时间可为空
    - 缺陷 `FN-APPLY-NULL-CONTRACT` [MEDIUM] apply 直接对入参 .trim()：空值触发 NPE（500）而不是业务异常（422）
- [第2层] `OrderService#generateOrderNo`  — com/jiuyan/banquet/service/OrderService.java:244
    - 目的未证实（证据档：unknown）
    - 缺陷 `FN-ORDER-NO-COLLISION` [HIGH] 订单号每秒只有 1000 个槽位，并发下单必然撞号（唯一键冲突 → 500）
- [第3层] `BanquetPackageRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/BanquetPackageRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:packages`
- [第3层] `OrderService#buildAddedItemsSnapshot`  — com/jiuyan/banquet/service/OrderService.java:185
    - 目的未证实（证据档：naming_hint）
- [第3层] `OrderService#buildPackageSnapshot`  — com/jiuyan/banquet/service/OrderService.java:159
    - 目的未证实（证据档：naming_hint）
    - 缺陷 `FN-SNAPSHOT-SEMANTICS` [HIGH] 订单快照：明细归属不校验，空明细静默回退成套餐默认明细
- [第3层] `OrderService#resolveFinalPrice`  — com/jiuyan/banquet/service/OrderService.java:149
    - 目的未证实（证据档：naming_hint）
- [第3层] `OrderRepository#existsByOrderNo`  — com/jiuyan/banquet/repository/OrderRepository.java:10
    - 目的未证实（证据档：unknown）
    - 读 `table:orders`
- [第4层] `OrderService#findProduct`  — com/jiuyan/banquet/service/OrderService.java:234
    - 目的未证实（证据档：naming_hint）
- [第4层] `OrderService#normalizeAddedItems`  — com/jiuyan/banquet/service/OrderService.java:223
    - 目的未证实（证据档：naming_hint）
    - 缺陷 `FN-ITEM-QUANTITY-NOVALIDATION` [MEDIUM] 明细归一化只查重复，不查 productId/quantity：数量可为空、为 0、为负
- [第4层] `OrderService#productSnapshot`  — com/jiuyan/banquet/service/OrderService.java:200
    - 目的未证实（证据档：unknown）
- [第4层] `OrderService#normalizePackageItems`  — com/jiuyan/banquet/service/OrderService.java:212
    - 目的未证实（证据档：naming_hint）
    - 缺陷 `FN-SNAPSHOT-SEMANTICS` [HIGH] 订单快照：明细归属不校验，空明细静默回退成套餐默认明细
    - 缺陷 `FN-ITEM-QUANTITY-NOVALIDATION` [MEDIUM] 明细归一化只查重复，不查 productId/quantity：数量可为空、为 0、为负
- [第5层] `ProductRepository#findByIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/ProductRepository.java:10
    - 目的未证实（证据档：naming_hint）
    - 读 `table:products`

### 流程 PATCH /api/orders/{id}/status
处理器 `com.jiuyan.banquet.controller.OrderController#updateStatus`　文件 `src/main/java/com/jiuyan/banquet/controller/OrderController.java`
入参：java.lang.Long, com.jiuyan.banquet.dto.OrderStatusRequest
端点级缺陷：INTERNAL_LEAK

- [第0层] `OrderController#updateStatus`  — com/jiuyan/banquet/controller/OrderController.java:66
    - 目的（confirmed_test）：修改订单状态
    - 另有 3 条仅数据流到达（不证明执行）
- [第1层] `OrderService#updateStatus`  — com/jiuyan/banquet/service/OrderService.java:111
    - 目的未证实（证据档：confirmed_annotation）
    - 另有 7 条仅数据流到达（不证明执行）
- [第2层] `OrderMapper#toResponse`  — com/jiuyan/banquet/mapper/OrderMapper.java:11
    - 目的未证实（证据档：naming_hint）
- [第2层] `OrderRepository#save`  — src/main/java/com/jiuyan/banquet/repository/OrderRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:orders`
- [第2层] `OrderService#findOrder`  — com/jiuyan/banquet/service/OrderService.java:239
    - 目的未证实（证据档：naming_hint）
- [第3层] `OrderRepository#findById`  — src/main/java/com/jiuyan/banquet/repository/OrderRepository.java
    - 目的未证实（证据档：unknown）
    - 读 `table:orders`

## 域：上传  `UploadController`
（名称来源：controller @Tag）

### 流程 POST /api/uploads/product-image
处理器 `com.jiuyan.banquet.controller.UploadController#uploadProductImage`　文件 `src/main/java/com/jiuyan/banquet/controller/UploadController.java`
入参：org.springframework.web.multipart.MultipartFile
端点级缺陷：UNHANDLED_HTTP_EXCEPTION, CFG-UPLOAD-ERROR-NO-PATH-LEAK

- [第0层] `UploadController#uploadProductImage`  — com/jiuyan/banquet/controller/UploadController.java:27
    - 目的（confirmed_test）：上传商品图片
- [第1层] `UploadService#uploadProductImage`  — com/jiuyan/banquet/service/UploadService.java:35
    - 目的未证实（证据档：unknown）
- [第2层] `UploadService#uploadImage`  — com/jiuyan/banquet/service/UploadService.java:43
    - 目的未证实（证据档：unknown）
    - 缺陷 `FN-UPLOAD-NO-CONTENT-SNIFF` [CRITICAL] 上传只信客户端自报的扩展名与 contentType：任意字节都以 .png 落盘
    - 缺陷 `FN-UPLOAD-NO-SIZE-LIMIT` [MEDIUM] 上传无体积上限：单请求 20MB 被完整写盘（上传放大 DoS）
- [第3层] `UploadService#extension`  — com/jiuyan/banquet/service/UploadService.java:72
    - 目的未证实（证据档：unknown）
    - 缺陷 `FN-UPLOAD-NO-CONTENT-SNIFF` [CRITICAL] 上传只信客户端自报的扩展名与 contentType：任意字节都以 .png 落盘

### 流程 POST /api/uploads/package-image
处理器 `com.jiuyan.banquet.controller.UploadController#uploadPackageImage`　文件 `src/main/java/com/jiuyan/banquet/controller/UploadController.java`
入参：org.springframework.web.multipart.MultipartFile
端点级缺陷：UNHANDLED_HTTP_EXCEPTION

- [第0层] `UploadController#uploadPackageImage`  — com/jiuyan/banquet/controller/UploadController.java:33
    - 目的（confirmed_test）：上传套餐图片
- [第1层] `UploadService#uploadPackageImage`  — com/jiuyan/banquet/service/UploadService.java:39
    - 目的未证实（证据档：unknown）
- [第2层] `UploadService#uploadImage`  — com/jiuyan/banquet/service/UploadService.java:43
    - 目的未证实（证据档：unknown）
    - 缺陷 `FN-UPLOAD-NO-CONTENT-SNIFF` [CRITICAL] 上传只信客户端自报的扩展名与 contentType：任意字节都以 .png 落盘
    - 缺陷 `FN-UPLOAD-NO-SIZE-LIMIT` [MEDIUM] 上传无体积上限：单请求 20MB 被完整写盘（上传放大 DoS）
- [第3层] `UploadService#extension`  — com/jiuyan/banquet/service/UploadService.java:72
    - 目的未证实（证据档：unknown）
    - 缺陷 `FN-UPLOAD-NO-CONTENT-SNIFF` [CRITICAL] 上传只信客户端自报的扩展名与 contentType：任意字节都以 .png 落盘

## 域：套餐分类  `PackageTypeController`
（名称来源：controller @Tag）

### 流程 GET /api/package-types
处理器 `com.jiuyan.banquet.controller.PackageTypeController#list`　文件 `src/main/java/com/jiuyan/banquet/controller/PackageTypeController.java`

- [第0层] `PackageTypeController#list`  — com/jiuyan/banquet/controller/PackageTypeController.java:31
    - 目的（confirmed_test）：获取套餐分类
- [第1层] `PackageTypeService#list`  — com/jiuyan/banquet/service/PackageTypeService.java:31
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `PackageTypeRepository#findAllByIsDeletedFalseOrderBySortOrderAscIdAsc`  — com/jiuyan/banquet/repository/PackageTypeRepository.java:15
    - 目的未证实（证据档：naming_hint）
    - 读 `table:package_types`

### 流程 POST /api/package-types
处理器 `com.jiuyan.banquet.controller.PackageTypeController#create`　文件 `src/main/java/com/jiuyan/banquet/controller/PackageTypeController.java`
入参：com.jiuyan.banquet.dto.CreatePackageTypeRequest

- [第0层] `PackageTypeController#create`  — com/jiuyan/banquet/controller/PackageTypeController.java:37
    - 目的（confirmed_test）：新增套餐分类
    - 另有 3 条仅数据流到达（不证明执行）
- [第1层] `PackageTypeService#create`  — com/jiuyan/banquet/service/PackageTypeService.java:38
    - 目的未证实（证据档：confirmed_annotation）
    - 另有 2 条仅数据流到达（不证明执行）
- [第2层] `PackageTypeMapper#toResponse`  — com/jiuyan/banquet/mapper/PackageTypeMapper.java:11
    - 目的未证实（证据档：naming_hint）
- [第2层] `PackageTypeRepository#findByName`  — com/jiuyan/banquet/repository/PackageTypeRepository.java:11
    - 目的未证实（证据档：naming_hint）
    - 读 `table:package_types`
- [第2层] `PackageTypeRepository#save`  — src/main/java/com/jiuyan/banquet/repository/PackageTypeRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:package_types`

### 流程 DELETE /api/package-types/{id}
处理器 `com.jiuyan.banquet.controller.PackageTypeController#delete`　文件 `src/main/java/com/jiuyan/banquet/controller/PackageTypeController.java`
入参：java.lang.Long

- [第0层] `PackageTypeController#delete`  — com/jiuyan/banquet/controller/PackageTypeController.java:43
    - 目的（confirmed_test）：删除套餐分类
- [第1层] `PackageTypeService#delete`  — com/jiuyan/banquet/service/PackageTypeService.java:55
    - 目的未证实（证据档：confirmed_annotation）
    - 另有 2 条仅数据流到达（不证明执行）
- [第2层] `PackageTypeMapper#toResponse`  — com/jiuyan/banquet/mapper/PackageTypeMapper.java:11
    - 目的未证实（证据档：naming_hint）
- [第2层] `BanquetPackageRepository#existsByBanquetTypeAndIsDeletedFalse`  — com/jiuyan/banquet/repository/BanquetPackageRepository.java:12
    - 目的未证实（证据档：unknown）
    - 读 `table:packages`
- [第2层] `PackageTypeRepository#findById`  — src/main/java/com/jiuyan/banquet/repository/PackageTypeRepository.java
    - 目的未证实（证据档：unknown）
    - 读 `table:package_types`
- [第2层] `PackageTypeRepository#save`  — src/main/java/com/jiuyan/banquet/repository/PackageTypeRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:package_types`

## 域：分类  `CategoryController`
（名称来源：controller @Tag）

### 流程 GET /api/categories
处理器 `com.jiuyan.banquet.controller.CategoryController#list`　文件 `src/main/java/com/jiuyan/banquet/controller/CategoryController.java`

- [第0层] `CategoryController#list`  — com/jiuyan/banquet/controller/CategoryController.java:31
    - 目的（confirmed_test）：获取商品分类
- [第1层] `CategoryService#list`  — com/jiuyan/banquet/service/CategoryService.java:31
    - 目的未证实（证据档：confirmed_annotation）
- [第2层] `CategoryRepository#findAllByIsDeletedFalseOrderBySortOrderAscIdAsc`  — com/jiuyan/banquet/repository/CategoryRepository.java:13
    - 目的未证实（证据档：naming_hint）
    - 读 `table:categories`

### 流程 POST /api/categories
处理器 `com.jiuyan.banquet.controller.CategoryController#create`　文件 `src/main/java/com/jiuyan/banquet/controller/CategoryController.java`
入参：com.jiuyan.banquet.dto.CreateCategoryRequest

- [第0层] `CategoryController#create`  — com/jiuyan/banquet/controller/CategoryController.java:37
    - 目的（confirmed_test）：新增商品分类
    - 另有 3 条仅数据流到达（不证明执行）
- [第1层] `CategoryService#create`  — com/jiuyan/banquet/service/CategoryService.java:38
    - 目的未证实（证据档：confirmed_annotation）
    - 另有 2 条仅数据流到达（不证明执行）
- [第2层] `CategoryMapper#toResponse`  — com/jiuyan/banquet/mapper/CategoryMapper.java:11
    - 目的未证实（证据档：naming_hint）
- [第2层] `CategoryRepository#findByName`  — com/jiuyan/banquet/repository/CategoryRepository.java:11
    - 目的未证实（证据档：naming_hint）
    - 读 `table:categories`
- [第2层] `CategoryRepository#save`  — src/main/java/com/jiuyan/banquet/repository/CategoryRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:categories`

### 流程 DELETE /api/categories/{id}
处理器 `com.jiuyan.banquet.controller.CategoryController#delete`　文件 `src/main/java/com/jiuyan/banquet/controller/CategoryController.java`
入参：java.lang.Long

- [第0层] `CategoryController#delete`  — com/jiuyan/banquet/controller/CategoryController.java:43
    - 目的（confirmed_test）：删除商品分类
- [第1层] `CategoryService#delete`  — com/jiuyan/banquet/service/CategoryService.java:55
    - 目的未证实（证据档：confirmed_annotation）
    - 另有 2 条仅数据流到达（不证明执行）
- [第2层] `CategoryMapper#toResponse`  — com/jiuyan/banquet/mapper/CategoryMapper.java:11
    - 目的未证实（证据档：naming_hint）
- [第2层] `CategoryRepository#findById`  — src/main/java/com/jiuyan/banquet/repository/CategoryRepository.java
    - 目的未证实（证据档：unknown）
    - 读 `table:categories`
- [第2层] `CategoryRepository#save`  — src/main/java/com/jiuyan/banquet/repository/CategoryRepository.java
    - 目的未证实（证据档：unknown）
    - 写 `table:categories`
- [第2层] `ProductRepository#existsByCategoryIdAndIsDeletedFalse`  — com/jiuyan/banquet/repository/ProductRepository.java:12
    - 目的未证实（证据档：unknown）
    - 读 `table:products`

## 域：health  `HealthController`
（名称来源：url segment）

### 流程 GET /api/health
处理器 `com.jiuyan.banquet.controller.HealthController#health`　文件 `src/main/java/com/jiuyan/banquet/controller/HealthController.java`

- [第0层] `HealthController#health`  — com/jiuyan/banquet/controller/HealthController.java:17
    - 目的（confirmed_test）：健康检查
    - 缺陷 `DEAD_BACKEND_ENDPOINT` [LOW] 后端 4 个接口前端从不调用
