# 系统架构

## 总体结构

校场通采用前后端分离的单体 B/S 架构。Vue SPA 由 Nginx 提供，FastAPI 负责 REST API、认证、权限、业务事务与 AI 编排，MySQL 是唯一业务事实源。AI 只通过可选的 OpenAI-compatible HTTP API 参与语言解析。

```mermaid
flowchart LR
    Browser[浏览器\nVue 3 + Element Plus] --> Nginx[Nginx\n静态资源与 /api 代理]
    Nginx --> FastAPI[FastAPI\nAPI / 鉴权 / Service / Schema]
    FastAPI --> MySQL[(MySQL 8.0\n业务数据与事务)]
    FastAPI -. 可选 HTTPS .-> LLM[OpenAI-compatible\nChat Completions]
    FastAPI --> Metrics[健康检查 / 统计聚合]
```

## 后端分层

- `api/v1`：HTTP 路径、状态码、依赖注入。
- `core`：配置、JWT、异常、校园时区、认证与管理员依赖。
- `schemas`：Pydantic v2 请求、响应和 AI 白名单。
- `services`：业务规则、事务、行锁、聚合和第三方模型适配。
- `models`：SQLAlchemy 2.0 实体和关系。
- `db`：Engine、Session、请求级 `get_db`。
- `alembic`：唯一正式结构变更入口。

## 前端分层

- `views`：用户、管理员和 AI 页面。
- `layouts`：认证和登录后布局。
- `stores/auth.js`：Token、用户和刷新恢复。
- `api/index.js`：唯一 Axios 实例、Bearer 和错误映射。
- `router`：懒加载、认证和 ADMIN 路由守卫。
- `utils`：校园时间、状态显示和 Token 存储。

## 核心请求流程

### 普通预约

1. Vue 表单提交 ISO `+08:00` 时间。
2. FastAPI 验证 JWT，并查询数据库当前用户。
3. Service 锁场地行，检查状态、分类、容量、营业时间和当前预约冲突。
4. 同事务插入 `PENDING` 预约并 commit。

### 审核与完成

1. 管理员路由统一经过 `require_admin()`。
2. 审批锁定预约，执行 `WHERE status='PENDING'` 条件更新。
3. 完成只允许已结束的 `APPROVED` 预约，保留审核信息。

### AI 预约

1. 模型把自然语言转换为严格 `RequirementPatch`。
2. FastAPI 合并服务器已验证需求。
3. 缺字段先澄清；完整后查询真实分类、设施、场地和可用区间。
4. 用户选择完全匹配推荐生成 JSON 草稿。
5. 明确确认后，在对话行锁与预约业务事务中调用原 `create_reservation(commit=False)`。
6. 成功时预约插入与草稿清除只 commit 一次。

## 部署关系

Docker Compose 包含四个服务：

- `db`：MySQL 8.0，持久化卷，只在内部网络。
- `migrate`：单次迁移并初始化角色，成功退出。
- `backend`：Python 3.11 + Uvicorn 生产命令，依赖 migrate 成功。
- `frontend`：多阶段构建，Nginx 提供 SPA 与 `/api` 代理。

