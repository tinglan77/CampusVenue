# 数据库设计：阶段 2.1

本阶段只建立账号体系的基础表。MySQL 8.0 是权威数据源，表结构变化由 Alembic 管理，不使用 SQLAlchemy `create_all()` 代替迁移。

## `roles` 角色表

| 字段 | MySQL 类型 | 可空 | 默认值 | 说明 |
|---|---|---:|---|---|
| `id` | `INTEGER` | 否 | 自增 | 主键 |
| `name` | `VARCHAR(50)` | 否 | 无 | 角色显示名称 |
| `code` | `VARCHAR(20)` | 否 | 无 | 唯一角色编码，如 `USER`、`ADMIN` |
| `created_at` | `DATETIME` | 否 | `CURRENT_TIMESTAMP` | 创建时间 |

`code` 使用唯一约束 `uq_roles_code`。角色编码是程序判断角色的稳定标识；角色名称只用于展示。

## `users` 账号表

| 字段 | MySQL 类型 | 可空 | 默认值 | 说明 |
|---|---|---:|---|---|
| `id` | `INTEGER` | 否 | 自增 | 主键 |
| `username` | `VARCHAR(50)` | 否 | 无 | 唯一登录名 |
| `password_hash` | `VARCHAR(255)` | 否 | 无 | 密码哈希；不保存明文密码 |
| `real_name` | `VARCHAR(50)` | 是 | `NULL` | 真实姓名 |
| `student_no` | `VARCHAR(32)` | 是 | `NULL` | 学号；本阶段不强制唯一 |
| `email` | `VARCHAR(100)` | 是 | `NULL` | 邮箱 |
| `phone` | `VARCHAR(20)` | 是 | `NULL` | 手机号 |
| `role_id` | `INTEGER` | 否 | 无 | 指向 `roles.id` 的外键 |
| `status` | `VARCHAR(20)` | 否 | `ACTIVE` | `ACTIVE` 或 `DISABLED` |
| `created_at` | `DATETIME` | 否 | `CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | 否 | `CURRENT_TIMESTAMP` | 更新时间，由 ORM 更新时维护 |

主要约束与索引：

- `uq_users_username` 保证用户名唯一。
- `fk_users_role_id_roles` 保证用户只能关联存在的角色；删除仍被账号引用的角色会被 `RESTRICT` 阻止。
- `ck_users_status_valid` 只允许启用或禁用两种状态。
- `ix_users_role_id` 支持按角色查询用户。
- `roles` 与 `users` 使用 InnoDB、utf8mb4 和 `utf8mb4_unicode_ci`。

时间字段使用不带时区的 `DATETIME`，默认值由 MySQL 的 `CURRENT_TIMESTAMP` 生成。部署时应明确数据库会话时区；本阶段不引入数据库级时区转换。

## 对象关系

```text
Roles 1 ───── N Users
  一个角色可以关联多个用户
  一个用户必须关联一个角色
```

SQLAlchemy 通过 `Role.users` 与 `User.role` 的双向 `relationship` 表达关系。关系不会自动级联删除账号，避免删除角色时意外移除用户。

## 初始化数据

`scripts/init_roles.py` 只创建：

| `code` | `name` |
|---|---|
| `USER` | 普通用户 |
| `ADMIN` | 管理员 |

初始化以 `code` 判重，只补齐缺失角色，不覆盖已有角色，也不创建默认管理员账号。

## 迁移操作

在已配置 `backend/.env` 的 Windows PowerShell 中执行：

```powershell
cd D:\code\thesis\campus-venue\backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
```

首个迁移版本为 `c30c6027d4fc`。阶段 7 完成后，`current` 应显示 `135c8de4f370 (head)`；`check` 应报告没有检测到新的升级操作。

## 阶段 3 场地资源表

第二个迁移版本为 `314731687020`，在保留认证数据的前提下新增：

- `venue_categories`：分类名称唯一、排序值非负、状态受限。
- `facilities`：设施名称唯一，可被多个场地复用。
- `venues`：分类外键 `RESTRICT`、容量和开放时段检查、场地状态检查。
- `venue_facilities`：`(venue_id, facility_id)` 复合主键和双外键 `RESTRICT`。

场地默认有每日相同的 `open_time` 与 `close_time`。公开条件为场地 `OPEN` 且分类 `ACTIVE`。场地 DELETE 采用逻辑停用，不物理删除。完整字段、索引和删除策略见 [场地资源管理模块](venue-resource-management.md)。

## 阶段 4 预约表

第三个迁移版本为 `c5caf1116610`，新增 `reservations`：

- 用户、场地和可空审核人外键均使用 `RESTRICT`，预约历史不会随用户或场地删除而级联丢失。
- 检查约束包括人数大于 0、开始早于结束和五种合法状态。
- 组合索引支持场地活跃状态时间冲突查询、用户创建时间分页、场地日期范围和审核人查询。
- 时间保存为校园本地无时区 `DATETIME`，API 层统一带 `+08:00`。

完整事务、锁和接口说明见 [预约核心业务](reservation-core.md)。

阶段 5 审核复用 `reservations.reviewed_by`、`reviewed_at`、`review_comment` 和外键/索引，没有数据库结构变化，也没有新增审核历史表。状态、锁和条件更新说明见 [预约审核模块](reservation-review.md)。

## 阶段 6 公告与评价

第四个迁移版本为 `3bedf7b246b8`，新增：

- `notices`：标题、正文、`DRAFT/PUBLISHED/ARCHIVED`、创建管理员外键、可空发布时间、创建/更新时间；状态与发布时间组合索引、创建人索引。
- `reviews`：唯一预约外键、1～5 星评分、可空 500 字内容、创建/更新时间。

`reviews.reservation_id` 唯一约束保证一条预约最多一条评价；评价不重复保存用户和场地，通过预约关系查询。完整口径见 [平台运营与数据管理](platform-operations.md)。

## 阶段 7 AI 对话

第五个迁移版本为 `135c8de4f370`，新增 `agent_conversations`：

- 用户外键 `RESTRICT`，严格用户归属。
- `messages`、`requirements`、`recommendations`、`pending_draft` JSON 状态。
- `last_status`、标题、创建/更新时间。
- `(user_id, updated_at)` 历史对话索引。
- 草稿只存在 JSON 中，确认前不写预约表；确认复用原预约事务与场地行锁。

完整架构与安全边界见 [AI 智能预约助手](ai-assistant.md)。

## 完整 ER 图

```mermaid
erDiagram
    ROLES ||--o{ USERS : has
    USERS ||--o{ AGENT_CONVERSATIONS : owns
    USERS ||--o{ NOTICES : creates
    USERS ||--o{ RESERVATIONS : submits
    USERS ||--o{ RESERVATIONS : reviews
    VENUE_CATEGORIES ||--o{ VENUES : contains
    VENUES ||--o{ RESERVATIONS : booked
    VENUES ||--o{ VENUE_FACILITIES : has
    FACILITIES ||--o{ VENUE_FACILITIES : used_by
    RESERVATIONS ||--o| REVIEWS : evaluated_by

    ROLES { int id PK string code UK string name }
    USERS { int id PK int role_id FK string username UK string password_hash string status }
    VENUE_CATEGORIES { int id PK string name UK string status int sort_order }
    VENUES { int id PK int category_id FK string name int capacity string status time open_time time close_time }
    FACILITIES { int id PK string name UK string description }
    VENUE_FACILITIES { int venue_id PK,FK int facility_id PK,FK }
    RESERVATIONS { int id PK int user_id FK int venue_id FK datetime start_at datetime end_at int people_count string status int reviewed_by FK }
    NOTICES { int id PK int created_by FK string title text content string status datetime published_at }
    REVIEWS { int id PK int reservation_id FK,UK int rating string content }
    AGENT_CONVERSATIONS { int id PK int user_id FK json messages json requirements json recommendations json pending_draft }
```

当前真实表：`roles`、`users`、`venue_categories`、`venues`、`facilities`、`venue_facilities`、`reservations`、`notices`、`reviews`、`agent_conversations`、`alembic_version`。

