# Spec Delta

## MODIFIED Requirements

### Requirement: 外部数据库的接入

数据库连接 MUST 通过环境变量提供，MUST 支持 SSL。数据库结构 MUST 用迁移管理，部署时执行迁移。缺失数据库配置时 web 进程 MUST 仍能提供静态页面，依赖数据库的功能返回未就绪。

#### Scenario: 迁移
- **WHEN** 在一个空数据库上执行迁移命令
- **THEN** 得到全部所需表结构

#### Scenario: 没有数据库也能看站
- **WHEN** 未配置数据库时启动 web 进程
- **THEN** 静态页面可访问，Agent 返回未就绪

### Requirement: 内容在 git，状态在数据库

数据库 MUST 只保存两类数据：能从已发布索引重建的派生数据，以及 git 无法保存的状态（用量、预算计数）。数据库中 MUST NOT 保存任何内容正文或访客留言作为事实来源，MUST NOT 包含留言表。

#### Scenario: 重建派生数据
- **WHEN** 清空派生数据表并运行同步任务
- **THEN** 派生数据从已发布索引完整重建

#### Scenario: 检查数据库表
- **WHEN** 对空库执行迁移后查看表清单
- **THEN** 表中不包含留言表，也不保存任何内容正文
