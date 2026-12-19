# 安全检查报告

## 已落实并验证

### 认证与密钥

- JWT 密钥由 `JWT_SECRET_KEY` 必填，使用 `SecretStr`；短值和示例占位值被拒绝。
- Access Token 固定 HS256、60 分钟默认有效期。
- bcrypt 哈希与随机盐；响应不返回密码/哈希。
- 应用、脚本和日志不输出完整 Token、密码或 AI Key。
- `.env` 和根部署 `.env` 均被 Git 忽略。

### 权限与归属

- 全部管理员 API 使用 `require_admin()`，包括用户、场地、预约、完成、公告和统计。
- 普通预约/评价只允许本人；他人资源统一 404。
- AI 对话每个操作都检查 `user_id`，管理员不能自动读取他人对话。
- 用户停用后旧 Token 下一次请求返回 401。
- 最后有效管理员保护与管理员自操作禁止已测试。

### 输入与数据库

- 请求和 AI 输出均由 Pydantic 白名单校验。
- 查询参数化；排序使用固定白名单。
- 状态转换检查旧状态，并使用行锁和条件更新。
- 通用异常响应不返回 SQL、堆栈或配置。
- 外键、唯一约束和 Check Constraint 由真实 MySQL 测试验证。

### AI 安全

- 系统和用户输入明确分隔，用户文本标记为不可信。
- 模型无数据库、工具、权限或代码执行能力。
- 输出不允许场地/设施/用户 ID 等额外字段。
- 场地、设施与可用性由后端真实查询。
- 推荐不等于预约；必须用户明确确认。
- 无 Key 或模型异常返回 `AI_UNAVAILABLE`，普通预约继续可用。

### Web 与部署

- CORS 来源由配置管理，方法覆盖 GET/POST/PATCH/PUT/DELETE/OPTIONS。
- FastAPI 默认 `debug=False`。
- 生产 Compose 后端不带 `--reload`。
- MySQL 无宿主机端口映射，仅内部网络。
- Nginx 配置 CSP、`X-Frame-Options: DENY`、`nosniff`、Referrer Policy、Permissions Policy。
- SPA 刷新回退已通过真实容器验证。
- 前端源码没有 `v-html`，AI/公告文本均用纯文本插值。

## 依赖与静态检查

- 前端 `npm audit`：0 vulnerabilities。
- 后端 `pip check`：无冲突。
- 只有 1 个 `axios.create`，认证 Pinia 只有 1 套。
- Docker 镜像使用非 root `appuser` 运行 FastAPI；前端 Nginx 使用官方镜像。

## 风险与边界

- 这是本科毕业设计规模的安全检查，不等同于商业渗透测试或安全认证。
- Access Token 无状态，退出仅清客户端 Token；尚无服务端吊销表。
- Token 存于 `localStorage`，若发生同源 XSS 可能被读取；当前通过 CSP、避免 `v-html` 和不返回 HTML 降低风险。
- HTTP 本地演示未启用 TLS；公网部署应由反向代理提供 HTTPS 并强制跳转。
- AI 第三方服务的数据处理政策取决于供应商；不要发送不必要的个人数据。
- 管理员账号和密钥轮换需按学校运维制度执行。

