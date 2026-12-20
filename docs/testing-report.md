# 最终测试报告

## 执行日期

2026-12-20，Windows 11，Python 3.12.2，Node 22.14.0，MySQL 8.0.41。

## 后端

```text
148 passed, 1 warning
```

- `pip check`：无冲突。
- Python `compileall`：通过。
- 唯一警告为 Starlette TestClient 内部 blocking portal 弃用。

覆盖：

- 认证、Token、密码、用户启停和角色。
- 分类、设施、场地、关联和权限。
- 预约规则、状态占用、可用时段、取消。
- 真实 MySQL 并发预约、审核、完成/取消竞争。
- 公告状态机、评价唯一性和匿名查询。
- 统计逐项对照数据库样例。
- AI 客户端 MockTransport、需求合并、真实 MySQL 检索、草稿、确认、归属、冲突、降级。
- 完整演示数据的全功能覆盖、幂等初始化、助手历史反序列化与清理。

## 前端

```text
Test Files  2 passed (2)
Tests       13 passed (13)
```

- Pinia 登录/恢复/退出/失效清理。
- 普通用户与管理员路由守卫。
- 运营和 AI 路由权限。
- 按需 Element Plus 与懒路由后全部通过。

生产构建：

- 入口 JS 280.60 kB，gzip 105.10 kB。
- 入口 CSS 52.30 kB，gzip 8.03 kB。
- 业务页面与 Element 组件均已拆成独立 chunk。
- 无 >500 kB chunk 警告。

## Playwright

最终优化后：

```text
12 passed (2.4m)
```

实际业务流程：

1. 用户注册、登录、刷新恢复、退出和普通用户 403。
2. 管理员创建分类、设施、场地并分页。
3. 普通用户搜索和匿名评价查看。
4. 用户 A 预约、用户 B 冲突、A 取消、B 重约。
5. 管理员批准并填写意见，用户查看结果。
6. 管理员拒绝，用户查看原因，另一用户重约。
7. 管理员停用用户、旧 Token 401、重新启用。
8. 公告草稿私有、发布可见、归档隐藏。
9. 预约结束前不可完成、结束后完成、一次性匿名评价。
10. 管理员仪表盘和用户个人统计与真实 API 一致。
11. Mock AI 多轮澄清、真实数据库推荐、草稿、确认。
12. 推荐后真实抢占返回 409，草稿失效；AI 不可用 UI 降级。

E2E 使用 `campus_venue_test`，teardown 删除用户、对话、公告、评价、预约、场地、分类和设施。

## 数据库

- Alembic head：`135c8de4f370`。
- `alembic check`：无差异。
- 从零迁移：清空测试库后 5 个 revision 顺序成功，11 张表完整。
- 备份恢复：删除 `reviews` 后从 15,030 字节真实 dump 恢复成功。
- 新管理员脚本：首次创建、二次幂等、角色 ADMIN。

## Docker

- `docker compose up -d --build`：成功。
- db/backend/frontend：health 均为 healthy。
- migrate：成功退出，backend 等待它完成后启动。
- Nginx `/`、SPA 回退、`/api/v1/health`：200。
- 安全头：CSP、Frame DENY、nosniff 实测存在。
- Compose 内登录、场地、预约、审核、统计成功。
- 无 AI Key 时 `AI_UNAVAILABLE`，普通预约成功。

## 真实 AI

- 真实模型：`deepseek-v4.1-flash`。
- 36 条真实评测，整体字段准确率 90.48%，完整需求匹配/澄清判断 77.78%。
- 2/36 请求错误，平均 3663.9 ms，P95 5574.9 ms。
- 真实业务 smoke：推荐→草稿不落库→确认创建 PENDING，约 3.62 秒。
- 详细结果见 [ai-evaluation.md](ai-evaluation.md)。

