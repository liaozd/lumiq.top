# Spec Delta

## MODIFIED Requirements

### Requirement: 只读的内容端点

服务 MUST 提供按类型列出和按 slug 读取内容的端点，只覆盖作品、知识库（若已发布），支持按语言筛选。端点 MUST 只支持读取，不提供任何创建、修改或删除，且 MUST NOT 提供文章类型的端点。

#### Scenario: 按语言列出作品
- **WHEN** 调用方以 `lang=zh` 请求作品列表
- **THEN** 得到全部中文作品的索引记录，字段与公开索引一致

#### Scenario: 按语言列出知识库
- **WHEN** 调用方以 `lang=zh` 请求知识库列表
- **THEN** 得到全部中文知识库条目的索引记录，字段与公开索引一致

#### Scenario: 按 slug 读取
- **WHEN** 调用方请求一个存在的作品 slug
- **THEN** 得到该作品的完整记录，包含正文与规范 URL

#### Scenario: 不存在的内容
- **WHEN** 调用方请求一个不存在的 slug、没有该语言版本的 slug，或请求已移除的文章类型
- **THEN** 返回 404，响应体说明原因

#### Scenario: 不支持写操作
- **WHEN** 调用方对内容端点发起 POST、PUT 或 DELETE
- **THEN** 返回 405
