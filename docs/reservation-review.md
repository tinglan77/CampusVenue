# 预约审核模块

本模块在阶段 4 预约模型上实现管理员审核闭环。现有 `reviewed_by`、`reviewed_at`、`review_comment` 字段已经满足要求，因此没有新增数据库迁移或审核历史表。

## 状态转换

```text
PENDING ──管理员批准──→ APPROVED
PENDING ──管理员拒绝──→ REJECTED
PENDING ──用户取消────→ CANCELLED
APPROVED ─用户取消────→ CANCELLED
```

- 管理员只能处理 `PENDING`。
- `APPROVED/REJECTED/CANCELLED/COMPLETED` 均不能再次审核。
- 批准和拒绝分别保存审核人、审核时间和审核意见。
- 拒绝后状态为 `REJECTED`，不占用时段。
- 批准后状态为 `APPROVED`，继续占用时段。

## 管理员接口

全部接口使用现有 `require_admin()`：

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/api/v1/admin/reservations` | 分页查询全部预约，默认仅 pending |
| GET | `/api/v1/admin/reservations/{id}` | 查看申请人与场地设施等完整详情 |
| POST | `/api/v1/admin/reservations/{id}/approve` | 批准待审核预约 |
| POST | `/api/v1/admin/reservations/{id}/reject` | 拒绝待审核预约 |

列表参数：

- `page`、`page_size`
- `status`：五种状态之一，或 `ALL`
- `keyword`：申请账号、姓名、学号或场地名称
- `venue_id`、`category_id`
- `date_from`、`date_to`，按校园自然日和预约开始时间筛选
- 白名单排序：`pending_first`、`created_at_desc/asc`、`start_at_desc/asc`

列表只返回审核必要申请人信息：ID、账号、姓名、学号、账号状态；不返回邮箱、电话或密码信息。

批准请求可以不带意见或提交：

```json
{"review_comment": "场地和时间符合要求，审核通过。"}
```

拒绝请求必须提交非空原因：

```json
{"review_comment": "该时段需用于学校统一活动。"}
```

## 审核事务

批准按以下顺序执行：

1. 普通读取目标 `venue_id`，不存在返回 404。
2. 对场地执行共享锁定读，保持与预约创建“先场地、后预约”的锁顺序。
3. 对预约执行 `SELECT ... FOR UPDATE`，不存在返回 404，非 `PENDING` 返回 409。
4. 检查预约尚未开始、场地存在且 `OPEN`、分类 `ACTIVE`、容量足够、时间仍在当前开放时段。
5. 执行条件更新：

   ```sql
   UPDATE reservations
   SET status='APPROVED',
       reviewed_by=:admin_id,
       reviewed_at=:campus_time,
       review_comment=:comment
   WHERE id=:id AND status='PENDING'
   ```

6. `rowcount` 必须为 1，否则 rollback 并返回 409。
7. commit 后重新加载关联数据并返回。

批准条件不满足时，事务 rollback，预约保持 `PENDING`，不修改场地或自动拒绝预约。

拒绝同样对预约行执行 `FOR UPDATE`，并执行 `WHERE status='PENDING'` 的条件更新。拒绝不需要场地当前可批准，因此管理员可以拒绝因场地停用等原因不再适合的申请。

两位管理员并发审核时，第一个事务更新并提交，第二个获得预约锁后看到非 `PENDING`，返回 409；条件更新是行锁之外的第二层防御。审核与用户取消竞争同一行时，数据库串行化事务，最终只出现合法状态，审核字段不会被取消操作清空。

## 管理员工作台

前端路由 `/admin/reservations`，只有 ADMIN 可以进入：

- 默认筛选待审核。
- 支持状态、关键词、分类、场地和日期范围。
- 分页展示编号、申请人、场地、日期时段、人数、目的和状态。
- 详情弹窗展示审核必要个人字段、分类、设施、用途和审核信息。
- 待审核记录提供“批准/拒绝”；已处理记录不再显示审核按钮。
- 批准意见可选，拒绝原因必填并限制 500 字。
- 409 时显示“该预约已被其他操作处理”，重新加载服务端列表，不把本地行直接改成成功。

## 用户审核结果

我的预约列表通过状态 Tag反映最新 `APPROVED/REJECTED`。预约详情展示审核时间和审核意见，拒绝原因使用同一个审核意见字段。

用户接口不返回审核管理员身份，只能查询本人预约。原有取消规则保持不变：

- `PENDING/APPROVED` 且尚未开始时可以取消。
- 取消不删除审核记录。
- 拒绝或完成状态不可取消。

