# 毕业答辩演示脚本

## 演示前准备

推荐先使用 Docker，演示稳定：

```powershell
Copy-Item .env.example .env
# 编辑随机数据库密码和 JWT_SECRET
# 如需稳定演示：AI_MOCK_MODE=true，并在界面明确说明使用 Mock
docker compose up -d --build
docker compose run --rm migrate sh -c "python scripts/init_admin.py && python scripts/init_demo_data.py init"
```

真实模型演示可设置有效 Key、`AI_MOCK_MODE=false`；应提前测试网络与费用额度。若模型失败，立即切换普通预约或 Mock，避免现场等待。

准备完整演示数据：设置 `DEMO_USER_PASSWORD` 后执行 `scripts/init_demo_showcase.py init`。该脚本会创建不同状态的场地、普通/停用用户、五类预约状态、历史趋势、评价、三种状态公告和演示助手历史，便于连续展示所有功能。

Docker 中可执行：

```bash
read -r -s -p "请输入演示用户密码（至少 8 位）: " DEMO_USER_PASSWORD
printf '\n'
docker compose exec -e DEMO_USER_PASSWORD backend \
  python scripts/init_demo_showcase.py init
unset DEMO_USER_PASSWORD
```

## 建议 8～12 分钟流程

1. **管理员登录**：展示角色标签、管理员导航。
2. **运营仪表盘**：指出实时用户、场地、待审核、完成数和趋势。
3. **资源管理**：展示分类/设施/场地列表，强调逻辑停用保留历史。
4. **普通用户登录**：浏览场地、分类、设施、开放时间、平均评分。
5. **AI 助手**：先输入不完整需求：“明天找可容纳20人的教室，需要投影仪”。
6. **澄清**：展示服务器询问开始/结束时间或用途。
7. **补充**：输入“下午两点到四点，用于项目讨论”。
8. **真实推荐**：展示容量、设施和可用时段，强调来自 MySQL。
9. **草稿**：点击推荐，指出“尚未创建真实预约”。
10. **确认预约**：点击确认后展示 PENDING 和预约编号，再到我的预约找到同一记录。
11. **审核**：管理员搜索用户预约，打开详情并批准，填写意见。
12. **结果**：用户刷新我的预约，展示已通过和审核意见。
13. **完成与评价**：已结束预约在管理审核页显示“完成”；完成后用户提交五星评价。
14. **匿名展示**：其他账号查看场地评价，只显示“校园用户”。
15. **冲突说明**：若时间允许，展示普通表单预约冲突或已知 E2E 结果。
16. **安全与测试**：展示 148/13/12 测试结果、真实 MySQL 并发、Docker healthy 和安全检查。

## 演示话术要点

- 推荐不等于预约：模型只解析语言。
- 只有明确确认后才调用原预约 Service。
- 场地行锁和当前读保证并发不重复。
- 审核与取消通过状态条件更新串行化。
- 拒绝释放时段，批准继续占用，完成保留历史。
- 退出清本地 Token，服务端无状态 Token 暂无主动吊销。
- Mock 100% 是确定性管线结果；真实模型实测为 90.48% 字段准确率、77.78% 完整匹配。

## 失败降级

- AI 超时/未配置：页面显示 AI_UNAVAILABLE，点击前往普通预约。
- 预约 409：说明已被其他用户占用，刷新时段后重选。
- Docker 未启动：使用本地 MySQL + Uvicorn + npm dev。
- 外部网络不可用：使用 `AI_MOCK_MODE=true`，明确说明这是 Mock 演示。

