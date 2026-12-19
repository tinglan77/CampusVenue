# 预约核心业务

本模块实现场地可用时段、预约提交、我的预约、详情和取消。新预约固定为 `PENDING`，不包含管理员审核、刷新 Token 或 AI 功能。

## 数据模型

`reservations` 表包含：

- `id`：主键、自增。
- `user_id`：非空外键到 `users.id`，`RESTRICT`。
- `venue_id`：非空外键到 `venues.id`，`RESTRICT`。
- `start_at`、`end_at`：MySQL `DATETIME`，非空，检查 `start_at < end_at`。
- `people_count`：非空整数，检查 `people_count > 0`。
- `purpose`：`VARCHAR(500)`，非空。
- `status`：`PENDING/APPROVED/REJECTED/CANCELLED/COMPLETED`，默认 `PENDING`。
- `reviewed_by`：可空外键到 `users.id`，为下阶段审核预留。
- `reviewed_at`、`review_comment`：可空，为下阶段审核预留。
- `cancel_reason`：可空取消原因。
- `created_at`：创建时间。

索引：

- `ix_reservations_venue_status_time(venue_id, status, start_at, end_at)`：场地冲突和占用查询。
- `ix_reservations_user_created(user_id, created_at)`：本人预约分页。
- `ix_reservations_venue_start(venue_id, start_at)`：场地日期范围查询。
- `ix_reservations_reviewed_by(reviewed_by)`：未来审核人查询。

普通唯一索引不能表达“两个任意时间区间是否相交”，因此预约冲突由数据库行锁和 Service 查询保证。

## 时间标准

业务时区固定为 `Asia/Shanghai`，并通过 `tzdata` 支持 Windows。

- API 输入必须是带时区的 ISO 8601 时间，前端提交 `+08:00`。
- 传入其他时区会先转换到 `Asia/Shanghai`。
- MySQL `DATETIME` 只保存校园本地无时区值，不让驱动隐式换算。
- API 输出无时区数据库值时统一附加 `+08:00`。
- 每个 SQLAlchemy MySQL 连接执行 `SET time_zone = '+08:00'`，保证 `CURRENT_TIMESTAMP` 与 Python 一致。
- 当前模型只支持每日统一开放时段和单自然日预约。

## 创建预约流程

`POST /api/v1/venues/{venue_id}/reservations` 需要登录。

1. 从当前登录用户依赖取得 `user_id`，忽略且拒绝客户端提交的 `user_id/status/reviewed_*`。
2. 在当前 Session 已经存在的认证查询事务中执行场地锁定读：

   ```sql
   SELECT * FROM venues WHERE id = :venue_id FOR UPDATE
   ```

3. 验证场地存在且 `OPEN`，并以共享锁定读确认分类仍为 `ACTIVE`。
4. 验证开始时间晚于当前时间、同一自然日、营业时段、容量和人数。
5. 对同一场地执行锁定读和重叠查询：

   ```sql
   SELECT id FROM reservations
   WHERE venue_id = :venue_id
     AND status IN ('PENDING', 'APPROVED')
     AND start_at < :new_end
     AND end_at > :new_start
   LIMIT 1
   FOR UPDATE
   ```

6. 有冲突时 rollback 并返回 HTTP 409。
7. 无冲突时插入 `PENDING` 行并 commit；提交后才返回成功。
8. 任何异常均 rollback，锁随事务结束释放。

InnoDB 默认 `REPEATABLE READ` 下，普通一致性读可能使用旧快照。关键场地锁和冲突查询使用当前锁定读，能够看到等待锁期间其他事务已经提交的预约。`FOR UPDATE` 锁定的是特定 `venues` 行，不同场地不共享这把排他锁，因此不会引入全局锁或进程锁。

## 占用与冲突

只有以下状态占用：

- `PENDING`
- `APPROVED`

`REJECTED`、`CANCELLED`、`COMPLETED` 不占用。

冲突条件严格为：

```text
existing.start_at < requested.end_at
AND existing.end_at > requested.start_at
```

因此 09:00—10:00 与 10:00—11:00 首尾相接不冲突；部分重叠和完全相同时间段均冲突。

## 可用时段

`GET /api/v1/venues/{venue_id}/availability?date=YYYY-MM-DD`

接口读取数据库场地开放时间和当天 `PENDING/APPROVED` 预约，对占用区间排序并合并重叠/连续区间，再从营业时间中计算空隙。当天查询会从当前时间之后开始计算。响应只包含场地、日期、开放时间及匿名时间区间，不包含用户、目的或其他预约信息。

```json
{
  "venue_id": 8,
  "date": "2026-12-22",
  "open_time": "08:00:00",
  "close_time": "22:00:00",
  "occupied": [
    {
      "start_at": "2026-12-22T09:00:00+08:00",
      "end_at": "2026-12-22T10:00:00+08:00"
    }
  ],
  "available": [
    {
      "start_at": "2026-12-22T08:00:00+08:00",
      "end_at": "2026-12-22T09:00:00+08:00"
    },
    {
      "start_at": "2026-12-22T10:00:00+08:00",
      "end_at": "2026-12-22T22:00:00+08:00"
    }
  ]
}
```

可用时段只用于展示。提交预约时会在场地锁保护下重新验证，不能把查询结果当作成功保证。

## 我的预约与取消

- `GET /api/v1/reservations`：只查询当前用户，支持页码、每页数量、状态、日期范围和白名单排序。
- `GET /api/v1/reservations/{id}`：只能查看本人；他人的 ID 统一返回 404。
- `POST /api/v1/reservations/{id}/cancel`：对本人预约行执行 `FOR UPDATE`，仅 `PENDING/APPROVED` 且尚未开始允许取消；条件更新状态、保存原因并提交。

并发取消同一预约时，第二个事务等待行锁后看到 `CANCELLED`，返回 409。取消保留历史行，不物理删除，因此时段重新成为可用区间。

## 前端

- `/venues`：开放场地卡片上的“立即预约”入口。
- `/venues/{id}/reserve`：场地摘要、日期、起止时间、人数、目的、实时占用/可用区间、409 冲突提示。
- `/my-reservations`：分页、状态筛选、详情、二次确认取消及取消原因。

前端日期使用原生 `date/time` 输入并通过 Element Plus 表单校验，组合成 `YYYY-MM-DDTHH:mm:ss+08:00`。前端会阻止已知占用冲突，但最终仍由后端锁和事务决定。

## 预约演示数据

从 `backend` 目录设置临时环境变量：

```powershell
$env:DEMO_USER_PASSWORD = "你自己设置的演示密码"
.\.venv\Scripts\python.exe scripts\init_demo_reservations.py init
```

脚本幂等创建 `demo_resident`、演示资源和一条未来 `PENDING` 预约，不修改已有正式用户。清理：

```powershell
.\.venv\Scripts\python.exe scripts\init_demo_reservations.py cleanup
.\.venv\Scripts\python.exe scripts\init_demo_data.py cleanup
```

自动化测试使用 `campus_venue_test`，与开发演示数据隔离。

