# mcp-tools Specification

## Purpose

把站点内容的能力以 MCP 工具的形式提供给外部 Agent，让客户的 Agent 能检索案例、读取文章，并按一段需求描述得到匹配的案例。工具与内容接口共用同一份实现，只读。

## Requirements

### Requirement: 提供一组只读工具
MCP 服务端 MUST 提供以下工具：搜索内容、读取作品、列出文章、读取文章、按需求推荐案例。所有工具 MUST 只读，MUST NOT 提供任何产生副作用的操作。

#### Scenario: 列出工具
- **WHEN** MCP 客户端连接并列出工具
- **THEN** 得到上述工具，且没有任何写入类工具

#### Scenario: 按需求推荐案例
- **WHEN** 客户端用一段中文需求描述调用推荐工具
- **THEN** 得到按匹配度排序的案例列表，每项带标题、摘要和规范 URL，不超过约定的条数上限

### Requirement: 工具与接口同源
MCP 工具 MUST 调用与内容接口相同的服务函数，MUST NOT 另行实现一套查询逻辑。

#### Scenario: 两边结果一致
- **WHEN** 对同一个 slug 分别通过内容接口和 MCP 工具读取
- **THEN** 返回的标题、摘要和正文一致

### Requirement: 工具输出带可访问的地址
每个返回内容条目的工具 MUST 在结果中给出该内容的规范 URL，使调用方可以直接引用。

#### Scenario: 结果含地址
- **WHEN** 搜索工具返回命中条目
- **THEN** 每条结果都包含 `https://www.lumiq.top` 下的页面地址

### Requirement: 连接受限流保护
MCP 端点 MUST 按客户端地址限制请求频率，超出时 MUST 返回限流错误而不是继续处理。

#### Scenario: 超出频率
- **WHEN** 同一客户端地址在单位时间内的调用超过上限
- **THEN** 后续调用收到限流错误
