# 数据视图（backend）

6 张表 / DTO 归属 9 个（未归属 10） / 不碰数据的可执行单元 46 个

> 「用途」由触达它的业务域推导，不是业务方原话。DTO 归属是字段重合推断。

## 表 products（实体 Product）
- 列 11（非空 8，主键 id）
- 用途（推导）：商品(5)、订单(2) 相关的数据
- 写入：ProductRepository#save
- 读取：3 个仓库方法
- 触达接口 10 个：DELETE /api/categories/{id}, DELETE /api/products/{id}, GET /api/products, PATCH /api/products/{id}/status, POST /api/orders, POST /api/packages
- 对应 DTO：CreateProductRequest（重合 0.86），ProductResponse（重合 0.73），UpdateProductRequest（重合 0.86）

## 表 packages（实体 BanquetPackage）
- 列 10（非空 7，主键 id）
- 用途（推导）：套餐(6)、订单(2) 相关的数据
- 写入：BanquetPackageRepository#save
- 读取：3 个仓库方法
- 触达接口 9 个：DELETE /api/package-types/{id}, DELETE /api/packages/{id}, GET /api/packages, GET /api/packages/{id}, PATCH /api/packages/{id}/status, POST /api/orders
- 对应 DTO：UpdatePackageRequest（重合 0.86），CreatePackageRequest（重合 0.86），PackageResponse（重合 0.73）

## 表 categories（实体 Category）
- 列 6（非空 5，主键 id）
- 用途（推导）：分类(3)、商品(2) 相关的数据
- 写入：CategoryRepository#save
- 读取：4 个仓库方法
- 触达接口 5 个：DELETE /api/categories/{id}, GET /api/categories, POST /api/categories, POST /api/products, PUT /api/products/{id}

## 表 orders（实体 BanquetOrder）
- 列 20（非空 17，主键 id）
- 用途（推导）：订单(5) 相关的数据
- 写入：OrderRepository#save
- 读取：3 个仓库方法
- 触达接口 5 个：GET /api/orders, GET /api/orders/{id}, PATCH /api/orders/{id}/status, POST /api/orders, PUT /api/orders/{id}
- 对应 DTO：OrderResponse（重合 0.9），UpdateOrderRequest（重合 0.81），CreateOrderRequest（重合 0.81）

## 表 package_types（实体 PackageType）
- 列 6（非空 5，主键 id）
- 用途（推导）：套餐分类(3)、套餐(2) 相关的数据
- 写入：PackageTypeRepository#save
- 读取：5 个仓库方法
- 触达接口 5 个：DELETE /api/package-types/{id}, GET /api/package-types, POST /api/package-types, POST /api/packages, PUT /api/packages/{id}

## 表 package_items（实体 PackageItem）
- 列 6（非空 5，主键 id）
- 用途（推导）：商品(2) 相关的数据
- 写入：无直接写入（可能经 JPA 级联）
- 读取：2 个仓库方法
- 触达接口 2 个：DELETE /api/products/{id}, PATCH /api/products/{id}/status

## 不读不写不改数据的可执行单元（46）
> 按「程序为处理数据而存在」的前提，这些最可疑；但入口可达的仍可能是纯编排/校验。
- `com.jiuyan.banquet.controller.HealthController#health`
- `com.jiuyan.banquet.controller.UploadController#uploadPackageImage`
- `com.jiuyan.banquet.controller.UploadController#uploadProductImage`
- `com.jiuyan.banquet.repository.OrderRepository#findByOrderNo`
- `com.jiuyan.banquet.repository.PackageItemRepository#deleteByBanquetPackageId`
- `com.jiuyan.banquet.repository.PackageItemRepository#findByBanquetPackageId`
- `com.jiuyan.banquet.service.CategoryService#lambda$delete$1`
- `com.jiuyan.banquet.service.OrderService#$deserializeLambda$`
- `com.jiuyan.banquet.service.OrderService#lambda$apply$0`
- `com.jiuyan.banquet.service.OrderService#lambda$buildPackageSnapshot$1`
- `com.jiuyan.banquet.service.OrderService#lambda$findOrder$3`
- `com.jiuyan.banquet.service.OrderService#lambda$findProduct$2`
- `com.jiuyan.banquet.service.OrderService#lambda$orderSpec$6158dec4$1`
- `com.jiuyan.banquet.service.OrderService#normalizeAddedItems`
- `com.jiuyan.banquet.service.OrderService#normalizePackageItems`
- `com.jiuyan.banquet.service.OrderService#normalizePage`
- `com.jiuyan.banquet.service.OrderService#normalizePageSize`
- `com.jiuyan.banquet.service.OrderService#orderSpec`
- `com.jiuyan.banquet.service.OrderService#packageItemSnapshot`
- `com.jiuyan.banquet.service.OrderService#parseDateScope`
- `com.jiuyan.banquet.service.OrderService#parseStatus`
- `com.jiuyan.banquet.service.OrderService#productSnapshot`
- `com.jiuyan.banquet.service.OrderService#resolveFinalPrice`
- `com.jiuyan.banquet.service.PackageService#$deserializeLambda$`
- `com.jiuyan.banquet.service.PackageService#lambda$applyBase$1`
- `com.jiuyan.banquet.service.PackageService#lambda$applyItems$2`
- `com.jiuyan.banquet.service.PackageService#lambda$applyItems$3`
- `com.jiuyan.banquet.service.PackageService#lambda$findPackage$0`
- `com.jiuyan.banquet.service.PackageService#lambda$findProduct$4`
- `com.jiuyan.banquet.service.PackageService#lambda$packageSpec$cdf9b199$1`
- `com.jiuyan.banquet.service.PackageService#normalizeItems`
- `com.jiuyan.banquet.service.PackageService#normalizePage`
- `com.jiuyan.banquet.service.PackageService#normalizePageSize`
- `com.jiuyan.banquet.service.PackageService#packageSpec`
- `com.jiuyan.banquet.service.PackageTypeService#lambda$delete$1`
- `com.jiuyan.banquet.service.ProductService#$deserializeLambda$`
- `com.jiuyan.banquet.service.ProductService#lambda$findCategory$1`
- `com.jiuyan.banquet.service.ProductService#lambda$findProduct$0`
- `com.jiuyan.banquet.service.ProductService#lambda$productSpec$d619ff4b$1`
- `com.jiuyan.banquet.service.ProductService#normalizePage`
