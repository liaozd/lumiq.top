# Spec Delta

## MODIFIED Requirements

### Requirement: 搜索页

搜索页 MUST 在浏览器端加载索引并即时返回结果，每条结果 MUST 显示标题、摘要、类型标签和指向页面的链接。类型标签只有作品与知识库（英文 `Work` 与 `Library`）；页面 MUST NOT 链接到已移除的文章地址。没有服务端时搜索 MUST 仍然可用。

#### Scenario: 输入即出结果

- **WHEN** 读者在搜索页输入关键词
- **THEN** 不刷新页面即显示匹配的页面

#### Scenario: 无结果

- **WHEN** 没有任何页面匹配
- **THEN** 显示明确的无结果提示

#### Scenario: 结果类型标签

- **WHEN** 搜索返回作品和知识库条目
- **THEN** 每条结果显示「作品」或「知识库」标签，不出现「文章」标签

## ADDED Requirements

### Requirement: 搜索范围只包含作品与知识库

构建搜索索引时 MUST 只收录作品与知识库内容，MUST NOT 收录文章。

#### Scenario: 索引文档来源

- **WHEN** 构建完成
- **THEN** 搜索索引中所有文档的来源只有作品与知识库，且每条文档的链接指向现存页面
