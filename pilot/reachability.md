# 可达性与删除候选（backend）

可执行节点 160：可达 115 / 待确认候选 3 / 图表盲区 24

入口：{'filter': 1, 'http': 25, 'main': 1, 'runner': 1}

> 无入口 ≠ 死代码。以下是**待确认**清单，不是删除指令。

## 接口声明但全仓库无调用点（最安全的候选）（3）
- `com.jiuyan.banquet.repository.OrderRepository#findByOrderNo`（REPO_OP，调用方 0）
- `com.jiuyan.banquet.repository.PackageItemRepository#findByBanquetPackageId`（REPO_OP，调用方 0）
- `com.jiuyan.banquet.repository.PackageItemRepository#deleteByBanquetPackageId`（REPO_OP，调用方 0）

## 图表盲区（24，**不是死代码**）
- `com.jiuyan.banquet.repository.CategoryRepository#findMaxSortOrder` —— 调用方是图表盲区（lambda/方法引用），无法判定
- `com.jiuyan.banquet.repository.PackageTypeRepository#findMaxSortOrder` —— 调用方是图表盲区（lambda/方法引用），无法判定
- `com.jiuyan.banquet.service.CategoryService#lambda$delete$1` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.CategoryService#lambda$create$0` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.OrderService#packageItemSnapshot` —— 被方法引用（::）使用，调用图不建模
- `com.jiuyan.banquet.service.OrderService#$deserializeLambda$` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.OrderService#lambda$orderSpec$6158dec4$1` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.OrderService#lambda$findOrder$3` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.OrderService#lambda$findProduct$2` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.OrderService#lambda$buildPackageSnapshot$1` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.OrderService#lambda$apply$0` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.PackageService#$deserializeLambda$` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.PackageService#lambda$packageSpec$cdf9b199$1` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.PackageService#lambda$findProduct$4` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.PackageService#lambda$applyItems$3` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.PackageService#lambda$applyItems$2` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.PackageService#lambda$applyBase$1` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.PackageService#lambda$findPackage$0` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.PackageTypeService#lambda$delete$1` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.PackageTypeService#lambda$create$0` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.ProductService#$deserializeLambda$` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.ProductService#lambda$productSpec$d619ff4b$1` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.ProductService#lambda$findCategory$1` —— lambda / 合成方法，调用图未建模 invokedynamic
- `com.jiuyan.banquet.service.ProductService#lambda$findProduct$0` —— lambda / 合成方法，调用图未建模 invokedynamic
