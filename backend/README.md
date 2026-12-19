# 后端骨架

后端使用 Python、FastAPI 和 SQLAlchemy 2.0。当前完成认证、资源、预约、审核、运营与 AI 预约助手：支持多轮需求澄清、真实场地推荐、草稿确认和原预约 Service 复用。

## 文件职责

- `app/main.py`：创建 FastAPI 应用、注册 CORS 和总路由。
- `app/core/config.py`：从环境变量读取配置，并用 `URL.create` 安全构造数据库地址。
- `app/db/base.py`：提供后续 ORM 模型使用的声明式 `Base`；当前不创建任何表。
- `app/db/session.py`：创建 Engine 和 `SessionLocal`，提供真实的 `SELECT 1` 检查。
- `app/models/role.py`、`app/models/user.py`：定义两张表、约束及双向 relationship。
- `app/models/venue_category.py`、`facility.py`、`venue.py`、`venue_facility.py`：资源模型与多对多关联。
- `app/models/reservation.py`：预约、五种状态、外键、检查约束和查询索引。
- `app/services/reservation_service.py`：时间/容量/状态校验、可用区间、行锁冲突、列表与取消。
- `app/api/v1/reservations.py`：预约业务 HTTP 接口。
- `scripts/init_demo_reservations.py`：开发预约演示数据。
- `app/services/reservation_review_service.py`：管理员列表、详情、批准条件、拒绝和条件更新。
- `app/api/v1/admin_reservations.py`：受 `require_admin()` 保护的审核接口。
- `app/models/notice.py`、`review.py`：公告和评价实体。
- `app/services/user_management_service.py`、`notice_service.py`、`review_service.py`、`statistics_service.py`：运营业务与聚合。
- `app/api/v1/admin_users.py`、`notices.py`、`reviews.py`、`statistics.py`：运营 HTTP 接口。
- `app/models/agent_conversation.py`：用户隔离的对话、需求、推荐和草稿 JSON 状态。
- `app/services/ai_client.py`、`ai_mock.py`：OpenAI-compatible 客户端与显式 Mock 解析器。
- `app/services/ai_requirements.py`、`assistant_service.py`：需求合并、澄清、真实检索、草稿和原子确认。
- `app/api/v1/assistant.py`：需要登录的助手接口。
- `app/services/role_seed.py`：按角色编码幂等补齐角色，可在事务中测试。
- `scripts/init_roles.py`：独立创建 `USER`、`ADMIN` 的命令行入口。
- `alembic/`：正式迁移环境与第一份建表迁移。
- `app/core/password.py`：bcrypt 随机盐哈希与失败关闭的密码验证。
- `app/core/tokens.py`：访问 Token 生成、强制声明和固定算法验证。
- `app/core/exceptions.py`：密码输入与各 Token 校验错误的明确类型。
- `app/api/v1/auth.py`：注册、登录和当前用户 HTTP 路由。
- `app/api/v1/admin.py`：只有一个受 ADMIN 依赖保护的管理员权限验证入口，不提前实现管理业务。
- `app/api/v1/resources.py`、`admin_resources.py`：公开资源查询和管理员资源维护。
- `app/services/category_service.py`、`facility_service.py`、`venue_service.py`：资源规则、查询、事务和删除保护。
- `scripts/init_demo_data.py`：幂等初始化或清理开发演示资源。
- `app/services/auth_service.py`：用户查询、注册事务与 rollback、登录校验。
- `app/core/dependencies.py`：Bearer Token 当前用户和管理员权限依赖。
- `app/schemas/user.py`、`app/schemas/auth.py`：输入校验和安全响应模型。
- `app/core/error_handlers.py`：400、401、409、500 安全响应映射。
- `app/api/v1/health.py`：实现服务健康检查与数据库健康检查，失败时不泄露敏感错误。
- `tests/test_health.py`：验证接口成功、失败和错误信息脱敏，不依赖真实 MySQL。

## 设计要点

Engine 在首次导入时创建，但 SQLAlchemy 只创建连接池，不会立即连接数据库。因此 MySQL 暂时不可用不会阻止应用启动。数据库是否真实可用只由 `/api/v1/health/db` 在执行查询后决定。

## 数据库迁移与初始化

确认 `backend/.env` 中的 MySQL 8.0 连接信息正确，并先创建开发数据库。所有命令均从 `backend` 执行：

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe scripts\init_roles.py
```

重复运行 `init_roles.py` 不会重复插入角色。脚本只创建 `USER` 和 `ADMIN`，不会创建默认管理员账号。

## 认证配置

`Settings` 从 `.env` 读取 `JWT_SECRET_KEY`、`JWT_ALGORITHM` 和 `ACCESS_TOKEN_EXPIRE_MINUTES`。密钥使用 `SecretStr` 保存，避免被配置对象意外打印。真实密钥只放在被 Git 忽略的 `.env` 中。

认证接口由总路由注册在 `/api/v1/auth` 下。受保护接口每次使用 Bearer Token 对应的用户 ID 查询最新数据库状态；账号被禁用或删除后会立即返回 401。测试数据库夹具始终重定向到 `campus_venue_test`，注册写入均在回滚事务中完成。

`GET /api/v1/admin/dashboard` 使用同一套 `require_admin()`，有效普通用户返回 403，有效管理员返回 200。前端管理页调用该真实接口，不只依赖菜单隐藏或路由元数据。

## 测试

不需要 MySQL 的快速测试：

```powershell
.\.venv\Scripts\python.exe -m pytest -m "not mysql" -q
```

包含真实 MySQL 约束与迁移状态的完整测试：

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

