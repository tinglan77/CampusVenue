# 校场通 CampusVenue：第二阶段认证功能实现

本文档合并阶段 2.1、2.2 和 2.3 的认证相关内容，覆盖账号数据模型、Alembic 迁移、角色初始化、密码哈希、JWT、后端认证接口、权限依赖、前端登录状态与验收方法。

认证功能的最终边界是：数据库保存账号和密码哈希，FastAPI 校验密码并签发 Access Token，受保护请求每次重新查询账号状态和角色，前端根据后端结果控制页面展示。前端守卫用于改善体验，后端依赖始终是权限的最终判断者。

## 1. 实现范围

### 1.1 已实现

- `roles`、`users` 数据表、约束及双向 ORM 关系。
- Alembic 首个认证迁移和角色幂等初始化。
- bcrypt 密码哈希和安全验证。
- HS256 Access Token 的签发与校验。
- 注册、登录、获取当前用户和管理员权限验证接口。
- 普通用户与管理员权限依赖。
- 登录、注册、受保护工作台、无权限页面及路由守卫。
- Pinia 登录状态、Token 恢复、Axios 拦截器和退出登录。
- 后端单元测试、MySQL 集成测试、前端单元测试和 Playwright 端到端测试。

### 1.2 本阶段不包含

- Refresh Token、服务端会话、主动吊销、强制全设备退出。
- 默认管理员账号或公开的管理员注册入口。
- 修改密码、找回密码和修改个人资料接口。
- 短信、邮箱验证码和第三方登录。
- Redis、黑名单或其他额外会话基础设施。

## 2. 总体调用关系

```text
注册 / 登录 / 当前用户请求
  ↓
api/v1/auth.py
  路由、HTTP 状态码、OAuth2 表单和响应模型
  ↓
services/auth_service.py
  账号查询、密码验证、事务提交与回滚
  ↓
models.User / models.Role + db.session.get_db
  ↓
MySQL
```

受保护请求的认证流程：

```text
Authorization: Bearer <token>
  ↓
core/dependencies.py
  ├─ OAuth2PasswordBearer 提取 Token
  ├─ core.tokens.decode_access_token 验证签名、时间和声明
  ├─ auth_service.get_user_for_authentication 查询最新账号与角色
  └─ get_current_user → require_admin
```

分层职责：

- Router 只处理 HTTP 输入、状态码和响应，不直接执行 SQL。
- Service 负责注册、查询、认证、事务以及唯一约束冲突后的回滚。
- Schema 负责请求校验和响应过滤，响应模型中不存在密码或密码哈希。
- `get_db()` 为每个请求创建并在结束后关闭独立的 SQLAlchemy Session。
- 预期业务错误由统一异常处理映射为安全响应，未知异常不返回内部堆栈。

## 3. 账号数据模型

### 3.1 `roles` 表

| 字段 | MySQL 类型 | 可空 | 默认值 | 说明 |
|---|---|---:|---|---|
| `id` | `INTEGER` | 否 | 自增 | 主键 |
| `name` | `VARCHAR(50)` | 否 | 无 | 角色显示名称 |
| `code` | `VARCHAR(20)` | 否 | 无 | 唯一角色编码，如 `USER`、`ADMIN` |
| `created_at` | `DATETIME` | 否 | `CURRENT_TIMESTAMP` | 创建时间 |

`code` 使用唯一约束 `uq_roles_code`。代码判断角色时使用稳定的 `code`，不使用可能修改的显示名称。

### 3.2 `users` 表

| 字段 | MySQL 类型 | 可空 | 默认值 | 说明 |
|---|---|---:|---|---|
| `id` | `INTEGER` | 否 | 自增 | 主键 |
| `username` | `VARCHAR(50)` | 否 | 无 | 唯一登录名 |
| `password_hash` | `VARCHAR(255)` | 否 | 无 | bcrypt 密码哈希 |
| `real_name` | `VARCHAR(50)` | 是 | `NULL` | 真实姓名 |
| `student_no` | `VARCHAR(32)` | 是 | `NULL` | 学号，本阶段不强制唯一 |
| `email` | `VARCHAR(100)` | 是 | `NULL` | 邮箱 |
| `phone` | `VARCHAR(20)` | 是 | `NULL` | 手机号 |
| `role_id` | `INTEGER` | 否 | 无 | 指向 `roles.id` 的外键 |
| `status` | `VARCHAR(20)` | 否 | `ACTIVE` | `ACTIVE` 或 `DISABLED` |
| `created_at` | `DATETIME` | 否 | `CURRENT_TIMESTAMP` | 创建时间 |
| `updated_at` | `DATETIME` | 否 | `CURRENT_TIMESTAMP` | ORM 更新时维护 |

关键约束：

- `uq_users_username`：用户名唯一，数据库约束是并发注册的最终裁决。
- `fk_users_role_id_roles`：用户必须关联一个存在的角色。
- 外键使用 `RESTRICT`，删除仍被账号使用的角色会被数据库阻止。
- `ck_users_status_valid`：只允许 `ACTIVE`、`DISABLED`。
- `ix_users_role_id`：支持按角色查询用户。
- 两张表使用 InnoDB、`utf8mb4` 和 `utf8mb4_unicode_ci`。
- 模型只保存 `password_hash`，不存在明文 `password` 字段。

时间字段使用不带时区的 `DATETIME`，默认值由 MySQL 的 `CURRENT_TIMESTAMP` 生成。部署时应明确数据库会话时区。

### 3.3 ORM 关系

```text
Role 1 ───── N User
```

- `Role.users` 对应一个角色下的多个用户。
- `User.role` 对应用户必须关联的一个角色。
- 两端通过 `back_populates` 建立双向关系。
- 未配置账号级联删除，避免删除角色时意外移除用户。

### 3.4 角色初始化

`scripts/init_roles.py` 调用 `app.services.role_seed.initialize_roles()`，按 `code` 查询并只补齐缺失项：

| `code` | `name` |
|---|---|
| `USER` | 普通用户 |
| `ADMIN` | 管理员 |

脚本可重复执行，不覆盖已有角色，不创建任何管理员账号。公开注册只能选择数据库中的 `USER` 角色。

### 3.5 迁移

认证表对应的 Alembic 迁移是 `c30c6027d4fc`。完整项目后续若增加其他业务表，当前 head 可能晚于该版本；认证验收要求该迁移已执行并存在 `roles`、`users` 和 `alembic_version`。

从 `backend` 目录执行：

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe scripts\init_roles.py
```

表结构只能通过 Alembic 演进，不使用 `create_all()` 代替迁移。完整数据库字段说明见 [数据库设计](database-design.md)。

## 4. 密码安全

密码工具位于 `app.core.password`：

```python
from app.core.password import get_password_hash, verify_password

hashed = get_password_hash("user-supplied-password")
assert verify_password("user-supplied-password", hashed)
```

bcrypt 会生成随机盐，所以相同明文每次生成的哈希不同。数据库只能保存 `get_password_hash()` 的返回值，不能保存或记录明文密码。

bcrypt 的输入上限是 72 字节而非 72 个字符，中文字符通常占 3 个 UTF-8 字节：

- 生成哈希时拒绝超过 72 字节的输入，避免 bcrypt 静默截断。
- 验证时遇到超长输入直接返回 `False`。
- 密码错误是正常结果，验证失败统一返回布尔值。
- 空值、超长值、损坏哈希和内部异常采用失败关闭策略。
- 错误类型包括 `PasswordValidationError`、`PasswordLengthError` 和 `PasswordHashingError`。
- 错误信息和日志不包含密码明文或完整哈希。

## 5. JWT 与配置

### 5.1 Token 内容与签发

`app.core.tokens` 固定使用 HS256：

```python
from app.core.tokens import create_access_token, decode_access_token

token = create_access_token(user_id)
payload = decode_access_token(token)
user_id = int(payload["sub"])
```

Access Token 只包含：

- `sub`：正整数用户 ID 的字符串形式。
- `iat`：签发时间。
- `exp`：过期时间。

Token 不包含用户名、密码、密码哈希或角色。角色与账号状态始终从数据库读取，避免 Token 中的旧角色信息绕过权限变更。

### 5.2 Token 校验

解码时执行以下检查：

1. 只接受 `HS256`，不信任 Token 头指定的其他算法。
2. 使用服务端密钥验证签名。
3. 验证过期时间、签发时间和三个必需声明。
4. 检查 `sub` 是正整数用户 ID 的字符串形式。
5. 区分过期、缺少声明、签名错误、声明错误和通用无效 Token。

对应异常包括 `ExpiredTokenError`、`MissingTokenClaimError`、`InvalidTokenSignatureError`、`InvalidTokenClaimError` 和通用 `InvalidTokenError`。JWT 只证明 Token 由持有密钥的服务签发且未被篡改，不能替代账号存在性与启用状态检查。

### 5.3 环境变量

```dotenv
JWT_SECRET_KEY=<至少 32 字节的随机值>
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

- `JWT_SECRET_KEY` 必填并使用 `SecretStr`。
- 示例占位值和少于 32 字节的密钥会导致 Settings 拒绝启动。
- `JWT_ALGORITHM` 只允许 `HS256`。
- `ACCESS_TOKEN_EXPIRE_MINUTES` 只允许 1～1440 的整数，默认 60。
- 开发密钥保存在被 Git 忽略的 `backend/.env`。
- 测试使用测试配置中的专用假值。
- 正式部署应由部署平台提供随机密钥，不使用硬编码回退值。

可生成 384 位随机材料：

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

把输出直接写入本机 `.env`，不要把真实密钥粘贴到文档、测试、日志或 Git。

## 6. 后端接口

统一前缀为 `/api/v1`。

| 方法 | 路径 | 权限 | 成功状态 | 用途 |
|---|---|---|---:|---|
| POST | `/auth/register` | 公开 | 201 | 注册普通用户 |
| POST | `/auth/login` | 公开 | 200 | 表单登录并获取 Token |
| GET | `/auth/me` | 已登录 | 200 | 获取当前数据库用户 |
| GET | `/admin/dashboard` | ADMIN | 200 | 最小管理员权限联调入口 |

### 6.1 注册

`POST /api/v1/auth/register` 使用 JSON：

```json
{
  "username": "student01",
  "password": "Example-Strong-Password-2026",
  "real_name": "示例用户",
  "student_no": "20260001",
  "email": "student01@example.edu.cn",
  "phone": "13800000000"
}
```

客户端不能提交 `role`、`role_id` 或 `is_admin`，多余字段返回 400。

服务固定读取数据库中的 `USER` 角色并生成 bcrypt 哈希。`USER` 角色未初始化时返回 500“系统角色配置缺失”，不会自动创建角色或降级为其他角色。

成功响应不包含密码或密码哈希：

```json
{
  "id": 1,
  "username": "student01",
  "real_name": "示例用户",
  "student_no": "20260001",
  "email": "student01@example.edu.cn",
  "phone": "13800000000",
  "status": "ACTIVE",
  "role": {
    "id": 1,
    "code": "USER",
    "name": "普通用户"
  },
  "created_at": "2026-12-19T15:00:00",
  "updated_at": "2026-12-19T15:00:00"
}
```

注册前查询用于尽早提示用户名已存在；并发情况下由数据库唯一约束作最终裁决。Constraint 冲突时 Service 回滚并返回 409，不泄漏 SQL 或驱动异常。

### 6.2 登录

`POST /api/v1/auth/login` 遵循 OAuth2 密码模式，使用表单：

```http
Content-Type: application/x-www-form-urlencoded

username=student01&password=Example-Strong-Password-2026
```

成功返回：

```json
{
  "access_token": "<signed-jwt>",
  "token_type": "bearer",
  "expires_in": 3600
}
```

`expires_in` 等于 `ACCESS_TOKEN_EXPIRE_MINUTES * 60`。

账号不存在、密码错误和账号禁用使用同一个 401 响应，避免泄露账号是否存在：

```json
{"detail": "用户名或密码错误"}
```

响应头包含 `WWW-Authenticate: Bearer`。

### 6.3 当前用户

`GET /api/v1/auth/me` 需要：

```http
Authorization: Bearer <signed-jwt>
```

每次请求都会验证 Token、从 `sub` 读取用户 ID、重新查询用户和角色，并确认账号存在且状态为 `ACTIVE`。安全用户信息字段与注册成功响应一致。

Token 缺失、格式错误、过期、签名无效、缺少声明、`sub` 非法、用户被删除或账号被禁用时统一返回 401 和 `WWW-Authenticate: Bearer`，不向客户端暴露具体签名或解析异常。

### 6.4 管理员权限

`require_admin()` 根据当前数据库用户的 `role.code == "ADMIN"` 判断权限，不读取查询参数或请求体中的角色字段。

最小验证入口：

```http
GET /api/v1/admin/dashboard
Authorization: Bearer <signed-jwt>
```

- ADMIN 用户：200。
- 有效的普通 USER：403。
- 无 Token、无效 Token、过期 Token、被禁用用户：401。

管理员成功响应中的后端文案为：

```json
{
  "message": "管理员权限验证通过",
  "user": {
    "id": 1,
    "username": "administrator",
    "status": "ACTIVE",
    "role": {
      "id": 2,
      "code": "ADMIN",
      "name": "管理员"
    }
  }
}
```

该接口不提供真实业务统计或用户管理功能。普通用户即使附加 `?role=ADMIN&is_admin=true` 仍然得到 403。

### 6.5 常见状态码

| 状态码 | 场景 |
|---:|---|
| 400 | JSON 或表单校验失败、字段过多、缺少必要字段 |
| 401 | 登录失败、Token 无效、账号不存在或已禁用 |
| 403 | 用户有效但不是 ADMIN |
| 409 | 用户名已存在或并发唯一约束冲突 |
| 500 | 角色配置缺失或未预期内部异常 |

验证错误响应会移除 Pydantic 原始 `input`，防止提交的密码被原样回显。应用不记录请求体、完整 Token、明文密码或 JWT 密钥。

## 7. 前端认证系统

前端复用现有 Vue 3、Vite、Element Plus、Vue Router、Pinia 和唯一 Axios 实例，没有增加第二套请求库。

### 7.1 页面和路由

| 路径 | 页面 | 访问规则 |
|---|---|---|
| `/login` | 登录 | 已登录用户返回工作台 |
| `/register` | 注册 | 已登录用户返回工作台 |
| `/` | 受保护工作台 | 必须登录，展示当前用户信息 |
| `/admin` | 管理员验证 | 必须登录且角色代码为 `ADMIN` |
| `/forbidden` | 无权限提示 | 普通用户访问管理员页面时进入 |

未登录访问受保护路径会跳转：

```text
/login?redirect=/原始目标
```

登录后只接受以单个 `/` 开头的站内地址，防止开放重定向。普通用户访问 `/admin` 会进入 `/forbidden`，同时后端管理员接口仍独立返回 403。

### 7.2 Pinia 状态

`src/stores/auth.js` 管理：

- `token`：Access Token。
- `user`：`/auth/me` 返回的安全用户信息。
- `initialized`：本次页面生命周期是否已尝试恢复会话。
- `restoring`：是否正在刷新恢复。
- `isAuthenticated`：存在结构正确且状态为 `ACTIVE` 的用户。
- `isAdmin`：当前用户角色代码是否为 `ADMIN`。

登录动作顺序：

1. 发送 OAuth2 表单登录请求。
2. 保存 Token 到状态和 `localStorage`。
3. 请求 `/auth/me` 获取最新用户信息。
4. 获取失败时清除刚保存的 Token，避免半登录状态。

页面刷新时 `localStorage` 只保留 Token，不保存用户资料。路由守卫只调用一次 `restoreAuthentication()`；恢复成功后重新填充用户，失败则清除本地状态。`initialized` 防止每次导航重复请求或递归跳转。

Token 的存储键是 `campus_venue_access_token`。

### 7.3 Axios 拦截器

`src/api/index.js` 只创建一个 Axios 实例：

- 请求拦截器读取当前 Pinia Token，添加 `Authorization: Bearer <token>`。
- 响应拦截器提取后端 `detail` 或安全校验错误，转换为 `ApiError`。
- 401 清除本地 Token 和用户状态；已有会话失效时提示重新登录。
- 403 提示没有权限。
- 超时、断网和 5xx 使用固定安全文案，不回显堆栈或请求敏感信息。

登录使用 `application/x-www-form-urlencoded`，注册使用 JSON，与后端和 Swagger 保持一致。

### 7.4 退出与无状态限制

退出按钮调用 `authStore.logout()`，清除 Pinia 用户、Token 和 `localStorage`，然后返回登录页。当前没有后端退出接口，前端不会伪造一次无效的登出请求。

Access Token 无状态，浏览器删除 Token 并不等于服务端立即吊销。Token 在有效期内若被其他主体持有仍可使用。账号禁用或删除会立即生效，因为每个受保护请求都会重新查询数据库。

若未来需要单 Token 吊销、强制所有设备退出或 Refresh Token，需要设计持久化会话、Token 版本或吊销表及清理策略。

## 8. 启动与准备

### 8.1 后端

确保 MySQL 已运行、`backend/.env` 已配置数据库和 JWT，然后执行迁移与角色初始化：

```powershell
cd D:\code\thesis\campus-venue\backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts\init_roles.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Swagger：<http://127.0.0.1:8000/docs>。

### 8.2 前端

```powershell
cd D:\code\thesis\campus-venue\frontend
npm install
npm run dev
```

浏览器：<http://localhost:5173>。

## 9. 自动化验证

### 9.1 后端

```powershell
cd D:\code\thesis\campus-venue\backend
.\.venv\Scripts\python.exe -m pytest -q
```

后端测试覆盖密码边界、JWT 声明与异常、注册事务和唯一冲突、登录失败统一响应、当前用户状态复查、管理员权限以及迁移状态。数据库测试使用独立的 `campus_venue_test`，通过事务回滚避免污染开发账号。

### 9.2 前端

```powershell
cd D:\code\thesis\campus-venue\frontend
npm test
npm run build
npm run test:e2e
```

- Vitest 验证登录、失败清理、刷新恢复、退出，以及匿名、普通用户、管理员和失效 Token 的路由行为。
- Vite build 验证全部页面和路由能够编译。
- Playwright 使用本机 Edge 和真实隔离后端完成完整认证流程。
- 端到端测试管理员只存在于 `campus_venue_test`，清理阶段删除 `e2e_admin` 和 `e2e_student`，不删除角色或表。

## 10. 手动验收

### 10.1 Swagger 与 PowerShell

1. 在 `/docs` 调用 `POST /api/v1/auth/register` 创建普通用户。
2. 点击 Authorize，输入用户名和密码完成 OAuth2 表单登录。
3. 调用 `/auth/me`，应返回安全用户信息和 `USER` 角色。
4. 使用无效 Token 调用 `/auth/me`，应返回 401。
5. 使用普通用户 Token 调用 `/admin/dashboard`，应返回 403。

PowerShell 示例：

```powershell
$register = @{
  username = "student01"
  password = "Example-Strong-Password-2026"
  real_name = "示例用户"
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/api/v1/auth/register" `
  -ContentType "application/json" `
  -Body $register

$token = Invoke-RestMethod -Method Post `
  -Uri "http://127.0.0.1:8000/api/v1/auth/login" `
  -ContentType "application/x-www-form-urlencoded" `
  -Body @{
    username = "student01"
    password = "Example-Strong-Password-2026"
  }

Invoke-RestMethod -Method Get `
  -Uri "http://127.0.0.1:8000/api/v1/auth/me" `
  -Headers @{ Authorization = "Bearer $($token.access_token)" }
```

手动注册会写入开发库。示例账号只应用于演示，不需要时通过受控数据库管理清理。

### 10.2 浏览器流程

1. 未登录访问首页应跳转登录页。
2. 注册普通账号，登录后应进入工作台，并显示姓名、普通用户角色和 `ACTIVE` 状态。
3. 刷新页面应保持登录，并在网络面板看到一次 `/api/v1/auth/me`。
4. 普通用户看不到管理入口，手动访问 `/admin` 应进入无权限页。
5. 使用普通用户 Token 请求管理接口应返回 403。
6. 点击退出登录应清除 `campus_venue_access_token` 并返回登录页。
7. 退出后访问 `/` 应再次跳转登录页。

### 10.3 管理员流程

公开注册不能创建管理员。管理员应在后续受控初始化流程中安全创建；阶段 2 的测试环境可只对隔离测试库准备 E2E 管理员：

```powershell
cd D:\code\thesis\campus-venue\backend
$env:DB_NAME = "campus_venue_test"
.\.venv\Scripts\python.exe tests\e2e_support.py setup
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

该辅助命令会拒绝非测试库。打开前端后用 `e2e_admin` 登录，应看到并进入管理员验证页；页面展示“后端管理员权限检查通过”，接口返回的 JSON 文案为“管理员权限验证通过”。验证后关闭后端，再清理测试账号：

```powershell
.\.venv\Scripts\python.exe tests\e2e_support.py cleanup
```

`cleanup` 只删除 `e2e_admin` 与 `e2e_student`，不删除角色或表。

## 11. 安全边界与后续扩展

- 后端是权限最终裁判，前端路由和导航只控制展示。
- 用户角色来自数据库，不由请求参数、Token 自定义声明或前端状态决定。
- 每次受保护请求检查最新用户状态，因此禁用账号会立即使旧 Token 失效。
- Access Token 无状态，目前不能主动吊销单个 Token 或刷新会话。
- 不得把仅删除浏览器 Token 描述为服务端即时吊销。
- 不得在公开注册表单增加管理员选项。
- 正式部署必须使用独立随机 JWT 密钥，通过部署平台或受保护的 `.env` 注入。
- 未来若增加持久化会话或刷新机制，需要同时设计撤销、过期清理、密钥轮换和数据库迁移。

本文档替代原来的阶段认证安全基础、后端认证接口和前端认证系统三份分册；独立数据库设计仍见 [数据库设计](database-design.md)。

