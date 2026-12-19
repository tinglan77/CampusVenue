# API 参考

本文件依据实际 FastAPI OpenAPI 整理，共 67 个方法/路径组合。在线文档：

- Swagger：`http://127.0.0.1:8000/docs`
- OpenAPI JSON：`http://127.0.0.1:8000/openapi.json`
- 开发代理：Vite `/api` → FastAPI；Docker 中 Nginx `/api/` → backend。

除健康、公开场地/公告/评价、登录注册外，受保护接口使用 `Authorization: Bearer <access_token>`。`/admin/*` 全部要求数据库当前角色 ADMIN。

## 认证

| 方法 | 路径 | 权限/说明 |
|---|---|---|
| POST | `/api/v1/auth/register` | 注册 USER；禁止角色字段 |
| POST | `/api/v1/auth/login` | OAuth2 表单登录 |
| GET | `/api/v1/auth/me` | 当前用户 |

## 用户与公共资料

| 方法 | 路径 | 权限/说明 |
|---|---|---|
| GET | `/api/v1/admin/users` | ADMIN；分页、关键词、角色、状态 |
| GET | `/api/v1/admin/users/{user_id}` | ADMIN；联系方式、预约概况 |
| PATCH | `/api/v1/admin/users/{user_id}/status` | ADMIN；启用/停用 |
| PATCH | `/api/v1/admin/users/{user_id}/role` | ADMIN；USER/ADMIN |

## 场地资源

| 方法 | 路径 | 权限/说明 |
|---|---|---|
| GET | `/api/v1/categories` | 公开 ACTIVE 分类 |
| GET | `/api/v1/facilities` | 公开场地使用设施 |
| GET | `/api/v1/venues` | 公开场地分页、关键词、分类/设施/排序 |
| GET | `/api/v1/venues/{venue_id}` | 公开详情，含评分摘要 |
| GET | `/api/v1/admin/categories` POST | ADMIN 列表/创建 |
| GET PATCH DELETE | `/api/v1/admin/categories/{category_id}` | ADMIN；引用保护删除 |
| GET POST | `/api/v1/admin/facilities` | ADMIN 列表/创建 |
| GET PATCH DELETE | `/api/v1/admin/facilities/{facility_id}` | ADMIN；使用情况和保护删除 |
| GET POST | `/api/v1/admin/venues` | ADMIN 列表/创建 |
| GET PATCH DELETE | `/api/v1/admin/venues/{venue_id}` | ADMIN；详情、修改、逻辑停用 |
| PUT | `/api/v1/admin/venues/{venue_id}/facilities` | ADMIN；整体替换关联 |

## 预约与审核

| 方法 | 路径 | 权限/说明 |
|---|---|---|
| GET | `/api/v1/venues/{venue_id}/availability?date=` | 公开匿名可用区间 |
| POST | `/api/v1/venues/{venue_id}/reservations` | 登录；创建 PENDING |
| GET | `/api/v1/reservations` | 本人分页、状态、日期、排序 |
| GET | `/api/v1/reservations/{reservation_id}` | 本人详情 |
| POST | `/api/v1/reservations/{reservation_id}/cancel` | 本人取消 |
| GET | `/api/v1/admin/reservations` | ADMIN；默认 PENDING |
| GET | `/api/v1/admin/reservations/{reservation_id}` | ADMIN；审核详情 |
| POST | `/api/v1/admin/reservations/{reservation_id}/approve` | ADMIN |
| POST | `/api/v1/admin/reservations/{reservation_id}/reject` | ADMIN；原因必填 |
| POST | `/api/v1/admin/reservations/{reservation_id}/complete` | ADMIN；已结束 APPROVED |
| GET | `/api/v1/admin/dashboard` | ADMIN 权限验证 |

## 公告

| 方法 | 路径 | 权限/说明 |
|---|---|---|
| GET | `/api/v1/notices` | 只返回 PUBLISHED |
| GET | `/api/v1/notices/{notice_id}` | 非 PUBLISHED 返回 404 |
| GET POST | `/api/v1/admin/notices` | ADMIN |
| GET PATCH DELETE | `/api/v1/admin/notices/{notice_id}` | ADMIN；仅草稿删除 |
| POST | `/api/v1/admin/notices/{notice_id}/publish` | 草稿发布 |
| POST | `/api/v1/admin/notices/{notice_id}/unpublish` | 已发布撤回草稿 |
| POST | `/api/v1/admin/notices/{notice_id}/archive` | 草稿/发布归档 |

## 评价

| 方法 | 路径 | 权限/说明 |
|---|---|---|
| POST | `/api/v1/reservations/{reservation_id}/review` | 本人 COMPLETED，仅一次 |
| PATCH | `/api/v1/reviews/{review_id}` | 本人修改评分/内容 |
| GET | `/api/v1/venues/{venue_id}/reviews` | 公开匿名评价与平均分 |
| GET | `/api/v1/my-reviews` | 本人评价 |

## 统计

| 方法 | 路径 | 权限/说明 |
|---|---|---|
| GET | `/api/v1/admin/statistics/overview` | ADMIN 用户/场地/预约状态 |
| GET | `/api/v1/admin/statistics/reservations?months=6..12` | ADMIN 月度趋势 |
| GET | `/api/v1/admin/statistics/venues` | ADMIN 热门和分类 |
| GET | `/api/v1/statistics/me` | 当前用户预约/评价统计 |

## AI 助手

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/assistant/conversations` | 新建本人对话 |
| GET | `/api/v1/assistant/conversations` | 本人历史 |
| GET | `/api/v1/assistant/conversations/{id}` | 本人详情 |
| POST | `/api/v1/assistant/conversations/{id}/messages` | 消息、澄清、增量需求 |
| POST | `/api/v1/assistant/conversations/{id}/draft` | 有效 FULL 推荐生成草稿 |
| POST | `/api/v1/assistant/conversations/{id}/confirm` | 明确确认并创建预约 |
| POST | `/api/v1/assistant/conversations/{id}/cancel-draft` | 清理草稿 |

## 健康

- `GET /api/v1/health`
- `GET /api/v1/health/db`

## 错误约定

| 状态码 | 含义 |
|---:|---|
| 400 | Pydantic/业务输入或非法状态动作 |
| 401 | 未登录、登录失败、Token 无效或用户被禁用 |
| 403 | 身份有效但非 ADMIN |
| 404 | 资源不存在，或为避免泄露而隐藏他人资源 |
| 409 | 唯一冲突、使用中、预约冲突、非法状态转换/草稿失效 |
| 500 | 安全通用错误，不返回 SQL 或堆栈 |

