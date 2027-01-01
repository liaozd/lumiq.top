# Spec Delta

## MODIFIED Requirements

### Requirement: 站内引用必须有效

内容中指向站内其他内容的链接 MUST 指向存在的页面；指向不存在的 slug 时 MUST 使构建失败。

#### Scenario: 引用不存在的案例

- **WHEN** 某知识库条目链接到不存在的案例 slug
- **THEN** 构建失败并指出包含该链接的文件

## ADDED Requirements

### Requirement: 作品与知识库按语言组织

作品与知识库的内容文件 MUST 以语言后缀命名；同一内容的不同语言版本通过相同的 slug 关联。某语言版本缺失时，系统 MUST NOT 生成该语言的页面或索引条目。

#### Scenario: 只有中文的知识库条目

- **WHEN** 某知识库条目只有中文版本
- **THEN** 中文路由下存在该条目页面，英文路由下不存在对应页面和索引条目

#### Scenario: 双语案例

- **WHEN** 某案例同时有中文和英文版本
- **THEN** 两种语言的路由下各有一个页面，索引中两条记录的 slug 相同、语言字段不同

### Requirement: 公开索引只包含作品与知识库

构建产出的公开索引类型 MUST 只包含作品与知识库，MUST NOT 产出文章索引或文章类型记录。

#### Scenario: 检查构建索引

- **WHEN** 构建完成
- **THEN** 索引文件只有作品与知识库两类，不存在文章索引文件，也不存在文章类型记录

## REMOVED Requirements

### Requirement: 按语言组织内容

**Reason**: 原要求以文章举例，随文章类型移除，改由「作品与知识库按语言组织」定义。
**Migration**: 语言后缀、slug 关联与缺失语言不生成页面的规则保持不变，仅适用范围收敛为作品与知识库。
