# Spec Delta

## REMOVED Requirements

### Requirement: 访客可提交留言

**Reason**: 站点收敛为五个栏目，联系页与留言表单整体移除，不再维护访客留言链路与防垃圾逻辑。
**Migration**: 已保存的留言由站长自行从数据库导出留存；服务删除 `inquiries` 端点与 CLI 后不再接收新留言。

### Requirement: 垃圾提交被拦截

**Reason**: 留言提交端点移除后不再需要诱饵字段与按地址频率拦截。
**Migration**: 面向所有请求的通用限流仍由 `platform-runtime` 的「按客户端地址限流」要求保留。

### Requirement: 站长可查看与处理

**Reason**: 留言表与相关 CLI 一并移除，数据库中不再保存留言。
**Migration**: 迁移前先导出需保留的留言；迁移文件负责删除留言表。
