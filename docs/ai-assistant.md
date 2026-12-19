# AI 智能预约助手

AI 助手采用“模型只解析语言 + FastAPI 确定性处理 + 原预约 Service 最终创建”的结构。模型不能访问数据库、用户权限、API Key 或预约写入能力。

## 模型配置

`backend/.env`：

```dotenv
AI_API_BASE_URL=https://api.openai.com/v1
AI_API_KEY=replace-with-your-model-api-key
AI_MODEL=gpt-4o-mini
AI_TIMEOUT_SECONDS=20
AI_MAX_RETRIES=1
AI_MOCK_MODE=false
```

- 第一版调用 OpenAI-compatible Chat Completions `/chat/completions`，由 `httpx` 发送。
- Key 使用 `SecretStr`，不会进入响应、日志或前端。
- 缺少 Key 或仍为占位值时，助手返回 `AI_UNAVAILABLE`，普通预约不受影响。
- `AI_MOCK_MODE=true` 使用独立确定性规则解析器，仅用于 Mock 测试和本地无 Key 演示，不表示真实模型已接入。
- 超时 1～120 秒，最多重试 3 次；只对 429/5xx/网络错误做有限退避。
- 输出最多读取 20,000 字符，输入消息最多 2,000 字符。
- 模型异常统一转换为内部 `AIUnavailableError`。

## 数据持久化

迁移 `135c8de4f370` 新增 `agent_conversations`：

- `id` 主键。
- `user_id` 非空外键到 `users.id`，`RESTRICT`，对话严格限定本人。
- `title VARCHAR(200)`。
- `messages JSON`：角色、纯文本内容、时间；最多保留 100 条。
- `requirements JSON`：服务器已验证的结构化需求。
- `recommendations JSON`：最近一次真实数据库推荐。
- `pending_draft JSON`：尚未确认的预约草稿，不是 `reservations` 记录。
- `last_status VARCHAR(40)`。
- `created_at`、`updated_at`。
- `(user_id, updated_at)` 索引支持历史对话列表。

用户只能读取自己的对话；他人的对话 ID 在查询、发消息、生成草稿、确认和取消时统一返回 404。管理员也不会自动获得其他用户对话的访问权。

## 自然语言需求

`RequirementPatch` 是严格白名单：

- `date`
- `start_time`、`end_time`
- `duration_minutes`
- `people_count`
- `category_name`
- `required_facilities`
- `purpose`
- `clear_category`、`clear_facilities`

`extra="forbid"`，模型输出任何 `venue_id/facility_id/category_id/status` 等字段都会失败并进入降级。真实模型只看到服务端校园当前时间和已验证的当前需求，用户输入放在不可信的 `untrusted_user_input` 区块。

服务器用 Pydantic 合并补丁：

- 新消息只更新明确提及字段。
- “人数改成 15，时间不变”保留原日期和时间。
- 修改日期或场地类型时保留其他条件。
- `start_time + duration_minutes` 可派生同日结束时间。
- 消息中的当前需求以数据库已验证状态为准，不信任模型自行总结的历史。

必要条件为日期、开始时间、结束时间（或开始时间+时长）、人数、目的。缺失或出现非法时间时返回 `NEEDS_CLARIFICATION`，不检索或推荐场地。

## 真实场地检索

完整需求才进入数据库检索：

1. 查询真实启用分类，对模型给出的文本做精确/包含匹配；不唯一视为分类未解析。
2. 查询真实设施字典，支持“投影/投影仪/投影设备”等文本别名；不存在或不唯一不能声称完全匹配。
3. 只查询 `Venue.status=OPEN` 且所属分类 `ACTIVE`。
4. 检查分类和容量。
5. 检查所需设施全部存在。
6. 调用阶段 4 `reservation_service.get_venue_availability`，确认所选时间完全位于真实可用区间。
7. 全部满足才标记 `FULL`，否则 `PARTIAL`。

排序规则：

- 完全匹配优先。
- 部分匹配按不满足条件数量更少优先。
- 容量满足时，空余容量越小越优先，避免过度占用大场地。
- 同等条件按场地名称和 ID 稳定排序。

推荐理由直接由数据库字段生成，例如容量、分类、设施和“没有已占用预约”。没有完全匹配时，只返回明确标记为 `PARTIAL` 的真实场地及不匹配原因；不会生成不存在的场地或设施 ID。

## 草稿与确认

只有当前 `recommendations` 中 `fully_matched=true` 的 venue_id 才能生成草稿。草稿有效期 10 分钟，记录场地快照、起止时间、人数、目的和过期时间，但不写 `reservations`。

任何新用户消息都会清除旧草稿和旧推荐，必须重新计算。取消草稿不会影响真实预约。

确认流程：

1. 锁定当前用户拥有的 `agent_conversations` 行。
2. 检查草稿存在、结构有效、当前时间未超过 `expires_at`。
3. 由草稿构建现有 `ReservationCreate`，客户端不能传任意 venue_id。
4. 调用 `reservation_service.create_reservation(..., commit=False)`。
5. 该方法仍执行原 `venues SELECT ... FOR UPDATE`、当前锁定读冲突查询、容量/营业/状态检查和 insert。
6. 成功时在同一个数据库事务中清除草稿、记录预约编号和 `RESERVATION_CONFIRMED`，然后只 commit 一次。
7. 冲突时原 Service rollback；助手把草稿标记失效并保存对话说明，再向客户端返回 409。

因此普通预约 API 与 AI 确认共享同一业务方法、同一 MySQL 行锁和冲突规则。重复确认因草稿已清除返回 409，不会创建第二条预约。

## AI API

全部需要登录：

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/api/v1/assistant/conversations` | 新建对话 |
| GET | `/api/v1/assistant/conversations` | 本人历史对话 |
| GET | `/api/v1/assistant/conversations/{id}` | 本人对话详情 |
| POST | `/api/v1/assistant/conversations/{id}/messages` | 发送需求或修改条件 |
| POST | `/api/v1/assistant/conversations/{id}/draft` | 从有效推荐生成草稿 |
| POST | `/api/v1/assistant/conversations/{id}/confirm` | 明确确认并调用原预约 Service |
| POST | `/api/v1/assistant/conversations/{id}/cancel-draft` | 取消草稿 |

状态：

- `NEW`
- `NEEDS_CLARIFICATION`
- `RECOMMENDATIONS_READY`
- `NO_MATCH`
- `DRAFT_READY`
- `RESERVATION_CONFIRMED`
- `AI_UNAVAILABLE`

## 前端

页面 `/assistant/reservation`：

- 历史对话、新建对话、纯文本消息列表。
- 输入框、发送/加载状态、错误与 AI 不可用提示。
- 日期、时间、人数、类型、设施和用途摘要。
- 多轮澄清与增量修改。
- 真实推荐卡片、完全/部分匹配、理由和不匹配原因。
- 10 分钟预约草稿、“修改条件”和明确“确认预约”按钮。
- 成功后显示预约编号、`PENDING` 和“查看我的预约”。
- `AI_UNAVAILABLE` 时提供“前往普通预约”，普通表单始终可用。

前端不使用 `v-html`，模型和公告文本都按纯文本插值。

## 评测与测试边界

`backend/evaluation/ai_requirements_cases.json` 包含 36 条中文需求，覆盖完整/缺失条件、相对与模糊日期、时长、非法时间、多人、真实/不存在设施、增量修改、提示词注入和模型非法值。

Mock 结构化输出处理评测：

- 用例：36
- 字段断言：63
- 字段一致率：100%
- 完整需求一致率：100%
- 澄清判断一致率：100%
- 36 条 Scripted Mock 输出通过 Schema；非法 0 人输出由客户端单元测试单独验证拒绝

该结果衡量的是“Mock 输出 → Pydantic → 需求合并 → 澄清判断”的确定性链路，不是真实大模型泛化准确率。当前环境未提供有效模型 API Key，**真实模型 API 尚未联调验证**；真实调用客户端通过 `httpx.MockTransport` 测试成功、401、429 重试、超时、断网、非法 JSON、额外 ID 字段和超长输出。

Playwright 的 AI 流程设置 `AI_MOCK_MODE=true`，应称为 Mock AI E2E。真实模型接入后，应使用额外评测集和真实 Key 单独执行联调并重新统计字段准确率。

