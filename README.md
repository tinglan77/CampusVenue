# 校场通 CampusVenue

校场通是面向高校公共场地的在线预约与管理平台。当前已完成阶段 8 最终验收与交付：认证、场地资源、预约审核、运营管理、评价统计、AI 预约助手、真实模型评测、Docker 部署、备份恢复、性能基线和论文资料均已整理。

## 最终交付导航

- [架构](docs/architecture.md)
- [API 参考](docs/api-reference.md)
- [部署与运维](docs/deployment.md)
- [测试报告](docs/testing-report.md)
- [安全检查](docs/security-review.md)
- [性能报告](docs/performance-report.md)
- [AI 评测](docs/ai-evaluation.md)
- [论文大纲与资料](docs/thesis-outline.md)
- [答辩演示脚本](docs/defense-demo.md)

最终实测状态：

- 后端：148 passed。
- 前端：13 passed；入口 JS 约 281 kB、CSS 约 52 kB。
- Playwright：12 passed。
- Docker Compose：MySQL、migrate、backend、Nginx frontend 实际构建运行。
- 真实 AI：36 条评测，字段准确率 90.48%，完整需求匹配/澄清判断 77.78%。
- MySQL：从零迁移、备份恢复、并发锁测试均实际执行。

## 当前能力

- Vue 3 + Vite + Element Plus 首页
- FastAPI 应用与 Swagger 文档
- `GET /api/v1/health`：后端进程健康检查
- `GET /api/v1/health/db`：用 SQLAlchemy 执行 `SELECT 1` 的真实 MySQL 连接检查
- SQLAlchemy 2.0 Engine、会话工厂和声明式基类
- Axios 统一请求封装与 Vite 开发代理
- 不依赖 MySQL 的健康检查自动化测试
- `roles`、`users` SQLAlchemy 模型与双向关系
- Alembic 首个迁移及迁移状态检查
- 以角色编码判重的 `USER`、`ADMIN` 初始化脚本
- bcrypt 密码哈希、随机盐与安全验证
- HS256 JWT 的生成、过期及签名验证
- 不复用单次认证状态的密码与 Token 异常体系
- 普通用户注册、OAuth2 表单登录和当前用户查询接口
- Bearer 身份依赖与基于数据库角色代码的管理员权限依赖
- Vue 登录、注册、受保护工作台、管理员验证页和 403 页面
- Pinia 登录状态、刷新恢复、统一退出和 Axios Bearer 自动注入
- Vue Router 登录保护、访客页面重定向和管理员角色守卫
- 普通用户 403、管理员 200 的真实管理员权限验证接口
- 场地分类、设施、场地和场地设施多对多模型
- 分类/设施管理、场地分页筛选、设施关联和逻辑停用接口
- 管理员分类、设施、场地管理页面与普通用户场地浏览页
- 可重复执行的开发演示数据初始化及清理脚本
- 预约模型、可用时段、提交、我的预约、详情和取消接口
- MySQL `SELECT FOR UPDATE` 场地行锁与当前锁定读冲突检测
- 校园 `Asia/Shanghai` 时间输入、存储、输出和 MySQL 会话时区统一
- 场地预约表单、实时占用/可用时段和我的预约页面
- 管理员预约分页、筛选、审核详情、批准和必填原因拒绝
- 审核人、审核时间、审核意见记录与用户侧结果展示
- 审核行锁、`WHERE status='PENDING'` 条件更新和并发审核保护
- 管理员用户搜索、详情、启停和 USER/ADMIN 角色管理
- 草稿/发布/归档公告与普通用户安全纯文本浏览
- 已批准且结束预约的安全完成转换
- 已完成预约的一次性评价、修改和匿名公开评价/平均分
- 管理员真实运营仪表盘、趋势/热门/分类统计和用户个人统计
- OpenAI-compatible AI 需求解析与严格 Pydantic 输出白名单
- 多轮澄清、结构化需求增量修改和 AI_UNAVAILABLE 降级
- 真实分类/设施/容量/可用性检索和可解释推荐
- 10 分钟预约草稿、明确用户确认、原 MySQL 行锁预约 Service 复用
- 用户隔离的 AI 对话持久化、Mock 模式、36 条结构化评测集和助手页面

## 目录结构

```text
campus-venue/
├── backend/
│   ├── app/
│   │   ├── api/v1/health.py
│   │   ├── api/v1/auth.py
│   │   ├── api/v1/admin.py
│   │   ├── api/v1/admin_resources.py
│   │   ├── api/v1/resources.py
│   │   ├── api/v1/reservations.py
│   │   ├── api/v1/admin_reservations.py
│   │   ├── api/v1/admin_users.py
│   │   ├── api/v1/notices.py
│   │   ├── api/v1/reviews.py
│   │   ├── api/v1/statistics.py
│   │   ├── api/v1/assistant.py
│   │   ├── core/config.py
│   │   ├── core/exceptions.py
│   │   ├── core/password.py
│   │   ├── core/tokens.py
│   │   ├── db/base.py
│   │   ├── db/session.py
│   │   ├── models/role.py
│   │   ├── models/user.py
│   │   ├── models/venue.py
│   │   ├── models/venue_category.py
│   │   ├── models/facility.py
│   │   ├── models/venue_facility.py
│   │   ├── models/reservation.py
│   │   ├── models/notice.py
│   │   ├── models/review.py
│   │   ├── models/agent_conversation.py
│   │   ├── services/role_seed.py
│   │   ├── services/auth_service.py
│   │   ├── services/category_service.py
│   │   ├── services/facility_service.py
│   │   ├── services/venue_service.py
│   │   ├── services/demo_data_service.py
│   │   ├── services/reservation_service.py
│   │   ├── services/demo_reservation_service.py
│   │   ├── services/reservation_review_service.py
│   │   ├── services/user_management_service.py
│   │   ├── services/notice_service.py
│   │   ├── services/review_service.py
│   │   ├── services/statistics_service.py
│   │   ├── services/ai_client.py
│   │   ├── services/ai_mock.py
│   │   ├── services/ai_requirements.py
│   │   ├── services/assistant_service.py
│   │   ├── services/ai_evaluation.py
│   │   ├── schemas/auth.py
│   │   ├── schemas/user.py
│   │   └── main.py
│   ├── alembic/
│   ├── scripts/init_roles.py
│   ├── scripts/init_demo_data.py
│   ├── scripts/init_demo_reservations.py
│   ├── tests/test_health.py
│   ├── .env.example
│   ├── requirements.txt
│   └── README.md
├── frontend/
│   ├── src/api/index.js
│   ├── src/layouts/AppLayout.vue
│   ├── src/layouts/AuthLayout.vue
│   ├── src/stores/auth.js
│   ├── src/utils/token-storage.js
│   ├── src/router/index.js
│   ├── src/views/LoginView.vue
│   ├── src/views/RegisterView.vue
│   ├── src/views/HomeView.vue
│   ├── src/views/AdminView.vue
│   ├── src/views/ForbiddenView.vue
│   ├── src/views/VenueBrowseView.vue
│   ├── src/views/admin/CategoryManagementView.vue
│   ├── src/views/admin/FacilityManagementView.vue
│   ├── src/views/admin/VenueManagementView.vue
│   ├── src/views/ReservationCreateView.vue
│   ├── src/views/MyReservationsView.vue
│   ├── src/views/admin/ReservationReviewView.vue
│   ├── src/views/admin/UserManagementView.vue
│   ├── src/views/admin/NoticeManagementView.vue
│   ├── src/views/OperationsDashboardView.vue
│   ├── src/views/NoticeListView.vue
│   ├── src/views/NoticeDetailView.vue
│   ├── src/views/AssistantReservationView.vue
│   ├── src/App.vue
│   ├── src/main.js
│   ├── e2e/auth-flow.spec.js
│   ├── .env.example
│   ├── package.json
│   └── vite.config.js
├── docs/project-setup.md
└── README.md
```

## Docker 快速启动

```powershell
Copy-Item .env.example .env
# 修改 .env 中随机数据库密码与 JWT；AI_API_KEY 可留空
docker compose up -d --build
docker compose ps
```

初始化管理员与演示资源：

```powershell
docker compose run --rm migrate sh -c "python scripts/init_admin.py && python scripts/init_demo_data.py init"
```

普通关闭使用 `docker compose down`，保留 MySQL volume。完整命令、备份恢复与故障处理见 [部署手册](docs/deployment.md)。

## 本地启动（Windows PowerShell）

以下命令均从仓库根目录 `campus-venue` 执行。

### 1. 后端

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

`.env` 中的数据库配置按本机 MySQL 8.0 实例修改。`.env` 已被 Git 忽略，不要提交真实密码。应用即使在没有 MySQL 时也能启动，只是数据库健康检查会失败。

另开一个 PowerShell 窗口，可直接验证接口：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/db
```

Swagger 文档地址：<http://127.0.0.1:8000/docs>。

### 2. 前端

```powershell
cd frontend
npm install
npm run dev
```

浏览器打开 <http://localhost:5173>。未登录时首页会跳转登录页；可以进入注册页创建普通用户，登录后进入受保护工作台。页面刷新会使用本地 Token 请求 `/auth/me` 恢复状态，失效 Token 会被清除。

### 3. 自动化测试

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```

只需要快速检查不依赖数据库的代码时，可使用：

```powershell
.\.venv\Scripts\python.exe -m pytest -m "not mysql" -q
```

前端状态与路由测试、生产构建：

```powershell
cd frontend
npm test
npm run build
```

真实 Edge 前后端端到端测试：

```powershell
cd frontend
npm run test:e2e
```

端到端命令会自动迁移并使用隔离的 `campus_venue_test`，准备临时管理员，启动 FastAPI 与 Vite，再用本机 Edge 完成注册、登录、刷新、权限和退出流程；测试结束后删除临时测试账号。它要求测试库可访问，并且本机安装了 Microsoft Edge。

## MySQL 准备

路线图指定 MySQL 8.0，但本轮不创建业务表。准备好本机服务后，可用具有建库权限的账号创建开发数据库：

```sql
CREATE DATABASE campus_venue_dev
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

再在 `backend/.env` 中填写对应主机、端口、用户名、密码和数据库名。数据库健康检查不能替代账号权限或数据库是否存在的人工确认；请以接口的实际返回为准。

连接信息配置完成后，在 `backend` 目录执行正式迁移和角色初始化：

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe scripts\init_roles.py
```

结构变化只通过 Alembic 迁移，不使用 `create_all()` 代替迁移流程。字段设计见 [数据库设计](docs/database-design.md)。

## 认证安全配置

`backend/.env` 还需要独立的 JWT 密钥。不要复用数据库密码，也不要把真实密钥写入 `.env.example`。可在 `backend` 目录生成随机值：

```powershell
py -c "import secrets; print(secrets.token_urlsafe(48))"
```

将输出放入本机 `.env` 的 `JWT_SECRET_KEY`，并保留：

```dotenv
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
```

配置缺失、密钥短于 32 字节、使用示例占位值或尝试其他算法时，Settings 会拒绝启动。账号模型、密码与 JWT、后端接口、权限依赖、前端状态恢复、路由守卫和手动验收见 [认证接口](docs/authentication-api.md)、[认证安全基础](docs/authentication-basics.md) 和 [前端认证](docs/authentication-ui.md)。

当前 Access Token 无服务端状态，前端退出只能清除本地 Token，不能提前吊销已签发 Token。

场地资源字段、关系、状态、接口、删除策略和管理页面见 [场地资源管理模块](docs/venue-resource-management.md)。

预约时间标准、可用时段、事务行锁、冲突逻辑、接口和预约页面见 [预约核心业务](docs/reservation-core.md)。

管理员审核接口、条件更新、并发规则、审核工作台和用户结果展示见 [预约审核模块](docs/reservation-review.md)。

用户/公告/完成预约/评价/统计接口、计算口径和页面说明见 [平台运营与数据管理](docs/platform-operations.md)。

模型配置、对话持久化、需求 Schema、真实检索、草稿确认、评测与降级见 [AI 智能预约助手](docs/ai-assistant.md)。

## 完整演示数据

数据库执行 `alembic upgrade head` 并创建至少一个有效管理员后，可一次初始化覆盖全部页面的演示数据：

```powershell
$env:DEMO_USER_PASSWORD = Read-Host "请输入演示用户密码（至少 8 位）"
.\.venv\Scripts\python.exe scripts\init_demo_showcase.py init
Remove-Item Env:DEMO_USER_PASSWORD
```

完整演示数据包含 6 个分类、12 项设施、12 个不同状态的场地、4 个可登录普通用户和 1 个停用账号、覆盖 PENDING/APPROVED/REJECTED/CANCELLED/COMPLETED 的 40 余条预约、不同评分评价、发布/草稿/归档公告，以及普通用户的历史 AI 助手对话。统计趋势覆盖最近 6 个月。重复执行不会重复插入记录。

可登录演示账号为 `demo_resident`、`demo_student`、`demo_teacher`、`demo_club`，密码是本次设置的 `DEMO_USER_PASSWORD`；`demo_disabled` 用于展示停用账号。管理员仍由 `scripts/init_admin.py` 单独创建。

清理完整演示数据：

```powershell
.\.venv\Scripts\python.exe scripts\init_demo_showcase.py cleanup
```

仅需要资源字典时可继续分别使用 `scripts/init_demo_data.py` 和 `scripts/init_demo_reservations.py`；完整验收和答辩演示推荐使用 `scripts/init_demo_showcase.py`。

Docker 中执行：

```bash
read -r -s -p "请输入演示用户密码（至少 8 位）: " DEMO_USER_PASSWORD
printf '\n'
docker compose exec -e DEMO_USER_PASSWORD backend \
  python scripts/init_demo_showcase.py init
unset DEMO_USER_PASSWORD
```

## 维护与后续可选优化

- 当前真实模型已经完成一次 36 条评测和业务 smoke；更换模型或提示词后应重新评测并记录结果。
- 公网部署仍需外部 Linux 服务器、域名、TLS 证书、监控和实际教学数据运营。
- 当前未引入 LangChain、多 Agent、RAG、Redis 或让模型直接操作数据库。

