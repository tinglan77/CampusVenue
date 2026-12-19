# 平台运营与数据管理

本模块聚合用户管理、公告、预约完成、评价、管理员仪表盘和个人统计。所有写操作由后端权限与状态规则控制，统计全部来自 MySQL 聚合查询。

## 用户管理

接口：

| 方法 | 路径 | 权限 |
|---|---|---|
| GET | `/api/v1/admin/users` | ADMIN |
| GET | `/api/v1/admin/users/{id}` | ADMIN |
| PATCH | `/api/v1/admin/users/{id}/status` | ADMIN |
| PATCH | `/api/v1/admin/users/{id}/role` | ADMIN |

- 列表只返回账号、姓名、学号、角色、状态和注册时间。
- 详情才返回邮箱、电话及按五种预约状态统计的数量。
- 不提供物理删除用户接口。
- 停用不删除、不自动取消预约；下一次受保护请求会因数据库状态为 `DISABLED` 返回 401，登录也被拒绝。
- 角色只接受 `USER` 和 `ADMIN`，与普通注册/资料 Schema 隔离。
- 管理员不能修改自己的状态或角色。
- 角色变更和停用 ADMIN 前锁定有效管理员行；最后一个有效管理员不能被停用或降级。

## 公告

`notices` 状态：

```text
DRAFT → PUBLISHED → DRAFT
DRAFT/PUBLISHED → ARCHIVED
```

- 创建固定为 `DRAFT`。
- 发布由服务端设置 `published_at`。
- 撤回恢复草稿并清空发布时间。
- 归档后不可编辑、不可恢复、不可删除。
- 仅草稿允许物理删除。
- 公开列表/详情只查询 `PUBLISHED`，归档和草稿猜 ID 也返回 404。
- 正文以纯文本保存，Vue 使用文本插值和 `white-space: pre-wrap` 展示，不使用 `v-html`。

公开接口为 `GET /api/v1/notices`、`GET /api/v1/notices/{id}`；管理员接口位于 `/api/v1/admin/notices`，包括创建、编辑和 publish/unpublish/archive 动作。

## 预约完成

`POST /api/v1/admin/reservations/{id}/complete` 仅允许：

```text
APPROVED + end_at <= 当前校园时间 → COMPLETED
```

通过预约行 `FOR UPDATE` 和 `UPDATE ... WHERE status='APPROVED'` 条件更新完成。提前完成、其他状态和重复完成均返回 409。完成不清除审核人、审核时间、审核意见；`COMPLETED` 不占用可用时段。

与用户同时取消时，两个操作竞争同一预约行锁，只能一个先改变状态；后一个看到新状态后返回 409。

## 评价

`reviews`：

- `reservation_id` 非空、唯一外键到 `reservations`，`RESTRICT`。
- `rating` 1～5。
- `content` 可空，最多 500 字。
- 不重复保存用户和场地，统一通过预约关系取得，避免数据不一致。

创建条件：

- 预约属于当前用户。
- 预约状态为 `COMPLETED`。
- 同一预约尚无评价。

唯一约束是重复评价的数据库最终保护，服务层同时先检查和 rollback。修改评价按“评价所属预约的用户”校验归属，不能改变 `reservation_id`。

公开场地评价：

- `GET /api/v1/venues/{id}/reviews` 返回评分、文字、时间、平均分和数量。
- 不返回账号、姓名、学号、邮箱或电话。
- 前端统一显示“校园用户”。
- 平均分由数据库 `AVG(review.rating)` 计算，无评价时返回 `average_rating = null`。
- 场地公开列表/详情返回 `average_rating` 和 `review_count`。

本人评价接口：

- `POST /api/v1/reservations/{id}/review`
- `PATCH /api/v1/reviews/{id}`
- `GET /api/v1/my-reviews`

用户预约响应包含自己的评价摘要，已完成且未评价的预约显示“去评价”，已评价显示“修改评价”。

## 统计口径

所有统计由 MySQL `COUNT`、`GROUP BY`、条件聚合和 `AVG` 计算。

管理员概览 `/admin/statistics/overview`：

- 用户总数：全部用户；启用数：`users.status='ACTIVE'`。
- 场地总数：全部场地；开放数：`venues.status='OPEN'`。
- 预约总数和五种状态数量：按 `reservations.status` 分组。

预约趋势 `/admin/statistics/reservations?months=12`：

- 提交数：按 `created_at` 所在校园月份分组。
- 批准数：有 `reviewed_at` 且当前状态为 `APPROVED/COMPLETED`，按审核月份分组。
- 拒绝数：当前状态 `REJECTED`，按审核月份分组。
- 返回完整 12 个月，没有数据的月份填 0。
- 月份由 Python 在 `Asia/Shanghai` 生成，数据库会话也固定 `+08:00`。

场地统计 `/admin/statistics/venues`：

- 有效使用只统计当前 `APPROVED` 或 `COMPLETED`。
- `PENDING`、`REJECTED`、`CANCELLED` 不计入热门使用次数。
- 热门场地按有效预约数量降序取前 5，并附已完成数量。
- 分类统计返回场地数量与有效预约数量。

个人统计 `/statistics/me`：

- 严格使用当前 Token 用户 ID。
- 返回全部预约及五种状态数量。
- `reviewed` 是该用户预约中已创建评价的数量。

## 前端页面

管理员：

- `/admin`：真实运营仪表盘、趋势柱图、状态卡片、热门场地、分类统计和最近待审核。
- `/admin/users`：搜索、角色/状态筛选、详情、启用/停用和角色调整。
- `/admin/notices`：草稿创建、编辑、发布、撤回、归档和草稿删除。
- `/admin/reservations`：对已结束的 `APPROVED` 预约显示“完成”。

普通用户：

- 工作台：个人预约和评价统计。
- `/notices`、`/notices/{id}`：已发布公告列表和纯文本详情。
- `/venues`：公开评分、评价数量、匿名评价详情。
- `/my-reservations`：完成预约的去评价/修改评价入口。

## 数据保护

- `notices.created_by` 使用 `RESTRICT`，保护创建管理员引用。
- `reviews.reservation_id` 使用 `RESTRICT`，不因用户或场地删除丢失评价。
- 用户使用停用而非删除。
- 不删除预约、评价和审核历史。
- E2E 清理按“评价 → 预约 → 公告 → 资源 → 用户”的外键顺序进行，仅操作 `campus_venue_test`。

