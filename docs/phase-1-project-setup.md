# 第一阶段：项目搭建记录

## 本轮边界

本轮严格对应路线图第 14 节：搭建可运行的 FastAPI 与 Vue 基础骨架，并验证最小联调。未创建用户、角色、场地、预约等业务模型，未安装或引入 Redis、Celery、消息队列、LangChain、Docker 等组件。

## 检查时的环境

检查日期：2026-12-19。

| 项目 | 检查结果 |
|---|---|
| 工作区 | `D:\code\thesis\campus-venue`，创建前为空 |
| Python | 3.12.2；与路线图的 Python 3.11 兼容 |
| Node.js | v22.14.0 |
| npm | 11.4.1 |
| Git | 2.56.0.windows.4 |
| MySQL 客户端 | PATH 中未找到 `mysql` 命令，服务状态待配置后验证 |

MySQL 未确认可用不阻碍创建和启动不访问数据库的骨架，但数据库健康检查不能据此声称成功。

## 请求链路

1. 浏览器访问 Vite 首页。
2. 首页通过统一的 Axios 实例请求 `/api/v1/health`。
3. Vite 开发服务器将 `/api` 代理到 `http://127.0.0.1:8000`。
4. FastAPI 路由返回运行状态，首页据此显示连接状态。
5. 数据库检查请求调用 SQLAlchemy Engine，真实执行 `SELECT 1`；失败时只返回脱敏的 503 信息。

## 已知边界

- CORS 来源由 `CORS_ORIGINS` 配置，默认只包含本地 Vite 地址；当前骨架只开放 `GET`。
- 默认数据库配置是占位值。真实 `.env` 不进入 Git。
- 健康检查不验证 MySQL 业务表，因为本轮尚未建立业务模型。
- 当前不创建 Alembic 迁移，待进入数据模型阶段后按真实模型初始化。

## 人工验收建议

- [ ] 后端安装依赖并启动，打开 `/docs`。
- [ ] `/api/v1/health` 返回 `status: ok`。
- [ ] 配置好 MySQL 后，`/api/v1/health/db` 返回 `database: connected`；未配置或服务不可用时返回 503。
- [ ] 前端安装依赖并启动，首页显示真实的后端连接状态。
- [ ] 停止后端后重新检测，前端显示“后端暂不可用”。
- [ ] 自动化测试通过，且无需真实 MySQL。
- [ ] `git status` 中没有 `.env`、虚拟环境或 `node_modules`。

