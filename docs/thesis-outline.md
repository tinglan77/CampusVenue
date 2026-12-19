# 毕业论文技术资料与大纲

正式题目：**《智能校园场地预约管理平台的设计与实现》**

本资料只整理当前真实实现的系统、代码位置和测试数据，不生成虚构参考文献。

## 第一章 绪论

可写内容：

- 高校公共场地人工登记、信息分散、时段冲突和运营数据难汇总的问题。
- 本课题目标：认证、资源、预约、审核、运营、评价和 AI 助手的单体闭环。
- 主要工作：MySQL 行锁、当前读、状态机、真实聚合统计、结构化 AI 与确定性业务分离。

本人需要补充：学校实际背景、调研数据、任务书原文引用。

## 第二章 相关技术

只写实际技术：

- B/S 与前后端分离。
- Vue 3、Vite、Element Plus、Pinia、Vue Router、Axios。
- FastAPI、Pydantic v2、SQLAlchemy 2.0、Alembic、MySQL 8.0。
- bcrypt、JWT/PyJWT。
- httpx 与 OpenAI-compatible Chat Completions。
- 自然语言结构化、白名单 Schema、Mock/真实评测。

可核实官方资料：

- Vue：<https://vuejs.org/guide/>
- FastAPI：<https://fastapi.tiangolo.com/>
- SQLAlchemy 2：<https://docs.sqlalchemy.org/en/20/>
- MySQL 8：<https://dev.mysql.com/doc/refman/8.0/en/>
- JWT：RFC 7519，<https://www.rfc-editor.org/rfc/rfc7519>
- PyJWT：<https://pyjwt.readthedocs.io/>
- bcrypt：<https://pypi.org/project/bcrypt/>

不要加入未使用的 Redis、微服务、LangChain、多 Agent 或大数据组件。

## 第三章 需求分析

- 角色：USER、ADMIN。
- 用户端：认证、浏览、可用时段、预约、取消、公告、评价、统计、AI。
- 管理端：资源、审核、完成、用户、公告、统计。
- 用例图：普通用户和管理员两条泳道。
- 核心规则：PENDING/APPROVED 占用，REJECTED/CANCELLED/COMPLETED 不占用；批准/拒绝仅 PENDING；完成仅结束后的 APPROVED。

## 第四章 系统设计

- 架构图使用 [architecture.md](architecture.md) Mermaid。
- 数据库 ER 使用 [database-design.md](database-design.md)。
- 功能模块对应 `backend/app/services`。
- 认证、预约、审核、运营、AI 流程见各自模块文档。
- 重点设计：
  - 场地行锁 + 当前锁定读。
  - 状态条件更新。
  - AI 解析与事实检索分离。
  - 草稿与真实预约分离。
  - 统一校园时区。

## 第五章 系统实现

建议小节与代码位置：

- 认证：`core/password.py`、`core/tokens.py`、`services/auth_service.py`。
- 资源：`models/venue*.py`、`services/category/venue/facility_service.py`。
- 预约：`services/reservation_service.py`。
- 审核：`services/reservation_review_service.py`。
- 运营：`user_management_service.py`、`notice_service.py`、`review_service.py`、`statistics_service.py`。
- AI：`ai_client.py`、`ai_requirements.py`、`assistant_service.py`。
- 数据库：5 个 Alembic revision，最终 head `135c8de4f370`。

## 第六章 系统测试

可直接引用 [testing-report.md](testing-report.md)：

- 后端 147 passed。
- 前端 13 passed。
- Playwright 12 passed。
- 并发：同场地预约 `[201,409]`、并发审核 `[200,409]`、完成/取消一个成功。
- Docker 四服务真实运行。
- 备份恢复与从零迁移。
- 性能数据和真实/Mock AI 评测分开表述。

## 第七章 总结与展望

总结：

- 完成角色认证、资源、预约审核、运营、评价统计和 AI 助手。
- 实现真实 MySQL 事务一致性。
- 建立 Mock 与真实模型分别评测。

展望：

- 更大规模真实模型评测与提示词优化。
- 通知、签到、信用体系、多级审核。
- TLS/公网运维、监控、密钥轮换和商业级安全评估。

## 截图清单

1. 登录/注册。
2. 用户工作台和场地卡片/匿名评价。
3. 可用时段与预约表单。
4. 我的预约与取消/审核结果。
5. 场地分类、设施、场地管理。
6. 预约审核详情、批准/拒绝、完成。
7. 用户管理停用提示。
8. 公告发布和用户公告详情。
9. 完成预约评价。
10. 管理仪表盘与个人统计。
11. AI 澄清、需求摘要、真实推荐、草稿、确认。
12. AI_UNAVAILABLE 降级页面。
13. Swagger、Docker healthy、测试输出。

## 论文中必须本人核对

- 学校格式、封面、页眉页脚。
- 指导教师与个人姓名信息。
- 截图使用最终版本。
- 测试日期与环境最终值。
- 调研/背景引用必须从真实文献补充。
- 不把 Mock 100% 写成真实模型准确率；真实模型当前结果见 [ai-evaluation.md](ai-evaluation.md)。

