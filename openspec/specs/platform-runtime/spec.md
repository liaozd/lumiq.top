# platform-runtime Specification

## Purpose

规定 `apps/api` 怎么跑起来：一个镜像里的 web 与定时任务进程、外部数据库的接入方式、定时任务、配置与密钥、限流与健康检查，以及它接管静态文件托管后的镜像组成。

## Requirements

### Requirement: 一个镜像，web 与定时任务分开部署
项目 MUST 用同一个镜像提供 web 进程和 worker 进程，默认分开部署：web 跑在前面的服务器上，MUST 在单个端口上同时提供静态页面、内容接口、MCP、Agent 和健康检查，并 MUST 支持多个 uvicorn 工作进程（`WEB_WORKERS`）；worker MUST 执行定时任务，MUST 可以与 web 部署在不同的主机上并通过同一个数据库协调。项目 MUST 仍能把定时任务嵌在 web 进程内运行（`EMBEDDED_WORKER`），供单容器场景使用；此时 web MUST 以单进程运行，配置互相矛盾时 MUST 拒绝启动并说明原因。部署 MUST 能用一条命令完成两处的发布，远程地址与数据库凭据 MUST NOT 进入仓库。运行时镜像 MUST NOT 包含 Node、构建工具链和前端源码。

#### Scenario: 启动 web 进程
- **WHEN** 运行 web 进程并访问根路径、一个案例页和一个内容接口
- **THEN** 三者都从同一个端口返回正确结果

#### Scenario: 定时任务嵌在 web 进程里（单容器）
- **WHEN** 以 `EMBEDDED_WORKER=true`、`WEB_WORKERS=1` 启动 web 进程并配置了数据库
- **THEN** 定时任务在同一个进程里被调度，不需要另起进程；进程日志里能看到定时任务已启动

#### Scenario: 分开部署（默认）
- **WHEN** 以 `EMBEDDED_WORKER=false`、`WEB_WORKERS=2` 启动 web 进程，并在另一台主机上另起 worker 进程
- **THEN** web 以两个工作进程提供页面和接口、不执行定时任务；定时任务只由 worker 进程执行

#### Scenario: 配置互相矛盾时拒绝启动
- **WHEN** 以 `EMBEDDED_WORKER=true`、`WEB_WORKERS=2` 启动 web 进程
- **THEN** 进程启动失败并退出，错误信息指出 `WEB_WORKERS` 必须是 1

#### Scenario: 一条命令发布两处
- **WHEN** 在运行 worker 的主机上执行部署命令
- **THEN** 镜像只构建一次，远程的 web 与本机的 worker 都更新到同一版本，远程地址和数据库凭据不出现在仓库里

#### Scenario: 目录形式的地址仍然有效
- **WHEN** 访客请求不带尾部斜杠的页面地址
- **THEN** 被重定向到带斜杠的同一页面，重定向为相对地址

### Requirement: 外部数据库的接入
数据库连接 MUST 通过环境变量提供，MUST 支持 SSL。数据库结构 MUST 用迁移管理，部署时执行迁移。缺失数据库配置时 web 进程 MUST 仍能提供静态页面，依赖数据库的功能返回未就绪。

#### Scenario: 迁移
- **WHEN** 在一个空数据库上执行迁移命令
- **THEN** 得到全部所需表结构

#### Scenario: 没有数据库也能看站
- **WHEN** 未配置数据库时启动 web 进程
- **THEN** 静态页面可访问，联系表单和 Agent 返回未就绪

### Requirement: 内容在 git，状态在数据库
数据库 MUST 只保存两类数据：能从已发布索引重建的派生数据，以及 git 无法保存的状态（用量、预算计数、留言）。数据库中 MUST NOT 保存任何内容正文作为事实来源。

#### Scenario: 重建派生数据
- **WHEN** 清空派生数据表并运行同步任务
- **THEN** 派生数据从已发布索引完整重建

### Requirement: 定时任务
worker MUST 周期执行：刷新已发布索引、重置每日计数、清理过期的用量记录。刷新 MUST 在 worker 启动时执行一次，之后按 `CONTENT_REFRESH_SECONDS` 周期执行（默认 6 小时：索引固化在镜像里，不换镜像不会变）。任务 MUST 用 PostgreSQL 承载的队列调度，不引入额外的消息中间件。

#### Scenario: 每日计数重置
- **WHEN** 新的一天开始且重置任务执行后
- **THEN** 各客户端地址的当日请求计数归零，全站当日 token 计数归零

#### Scenario: 同一任务不并发执行
- **WHEN** 上一次刷新尚未结束时又到了下一次刷新的时间
- **THEN** 不会有两个刷新任务同时运行

### Requirement: 配置与密钥不入库
全部配置 MUST 来自环境变量。仓库 MUST 提供只含占位符的 `.env.example`，MUST NOT 包含任何真实的数据库地址、密钥或账号。

#### Scenario: 缺少必需配置
- **WHEN** 启动时缺少某个必需的环境变量
- **THEN** 启动失败并指出缺少的变量名

### Requirement: 按客户端地址限流
服务 MUST 按客户端地址实施限流。只有在显式开启信任代理时，MUST 才从转发头读取客户端地址；否则 MUST 使用直连地址。

#### Scenario: 未开启信任代理
- **WHEN** 请求带有伪造的转发头但未开启信任代理
- **THEN** 限流按直连地址计数

### Requirement: 健康检查区分存活与就绪
服务 MUST 提供存活检查和就绪检查两个端点。就绪检查 MUST 报告索引、数据库与模型配置各自的状态。

#### Scenario: 依赖未就绪
- **WHEN** 数据库不可达
- **THEN** 存活检查返回成功，就绪检查返回失败并列出未就绪的依赖
