# 部署与运维手册

## 状态

- 本地 Windows + MySQL 8.0：已实际运行。
- Docker Compose 四服务：已实际构建、启动和验证。
- 公网 Linux 服务器：当前无外部服务器，未执行公网发布。
- HTTPS：已提供 Nginx 代理关系，证书需部署环境配置。

## 本地开发

后端：

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# 修改 .env 中真实数据库、JWT 和可选 AI 配置
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe scripts\init_roles.py
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

前端：

```powershell
cd frontend
npm install
npm run dev
```

## 初始化首个管理员

密码只通过环境变量传入，不写代码/命令历史中的明文常量：

```powershell
$env:INITIAL_ADMIN_USERNAME = "campus_admin"
$env:INITIAL_ADMIN_PASSWORD = "交互或密码管理器提供的强密码"
.\.venv\Scripts\python.exe scripts\init_admin.py
Remove-Item Env:INITIAL_ADMIN_PASSWORD
```

脚本幂等；已存在同名普通用户时拒绝自动提升为 ADMIN。初始化后应从部署环境变量中移除初始密码。

## Docker Compose

```powershell
Copy-Item .env.example .env
# 修改随机密码/JWT；AI_API_KEY 可留空
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

访问 `http://localhost:${APP_PORT}`，默认示例为 8080。

初始化管理员与演示数据：

```powershell
docker compose run --rm migrate sh -c "python scripts/init_admin.py && python scripts/init_demo_data.py init"
```

前提：根 `.env` 已设置 `INITIAL_ADMIN_USERNAME/INITIAL_ADMIN_PASSWORD`。初始化后删除初始密码配置并重启受影响服务。

初始化覆盖所有页面的完整演示数据：

```bash
read -r -s -p "请输入演示用户密码（至少 8 位）: " DEMO_USER_PASSWORD
printf '\n'
docker compose exec -e DEMO_USER_PASSWORD backend \
  python scripts/init_demo_showcase.py init
unset DEMO_USER_PASSWORD
```

脚本要求数据库中已有有效管理员。它会幂等创建资源、活动/停用演示用户、五类状态的预约、近 6 个月统计、评价、三种状态公告和演示助手历史。可登录普通账号为 `demo_resident`、`demo_student`、`demo_teacher`、`demo_club`，密码为命令中输入的 `DEMO_USER_PASSWORD`。

清理完整演示数据使用：

```bash
docker compose exec backend python scripts/init_demo_showcase.py cleanup
```

日常命令：

```bash
docker compose ps
docker compose logs -f backend
docker compose logs -f frontend
docker compose down
```

`docker compose down` 保留 `mysql_data` volume；不要用 `down -v` 作为普通关闭命令。

## Compose 验证结果

- `db`：MySQL 8.0 healthy，无宿主 3306 端口。
- `migrate`：执行 `alembic upgrade head` 和角色初始化后成功退出。
- `backend`：Uvicorn 生产命令、非 root，healthcheck healthy。
- `frontend`：Node 构建后由 Nginx 提供，`/`、SPA `/admin/reservations` 和 `/api` 均 200。
- Nginx CSP、Frame DENY、nosniff、Referrer/Permissions Policy 实测存在。
- Compose 中验证登录、公开场地、创建预约、管理员审核、统计。
- Compose 未配置 AI Key 时返回 `AI_UNAVAILABLE`，普通预约正常。

## 环境变量

根部署 `.env`：MySQL 密码、应用用户、JWT、端口、可选初始管理员、AI 配置。

后端 `.env` 本地开发另有 DB host/port 等。真实 `.env` 永不提交。

## 迁移

迁移只在单次 `migrate` 服务执行，后端依赖它成功，多副本不会同时跑迁移。迁移失败时：

1. 停止新后端启动。
2. 保存 `docker compose logs migrate`。
3. 从最近备份恢复。
4. 修复迁移并先在隔离数据库验证。
5. 不要直接改生产表后再把迁移标记为已完成。

从零迁移已实际验证：隔离测试库清空后依次执行 5 个 revision，最终 `135c8de4f370`，11 张表完整。

## 备份与恢复

备份：

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\backup_database.py --output ..\backups\campus_venue.sql
```

Linux 将 `--mysql-binary-dir` 指向含 `mysqldump/mysql` 的目录，或写入 `MYSQL_BINARY_PATH`/PATH。脚本使用临时权限文件，不在命令行参数暴露密码，dump 参数包含事务一致性和 routines/triggers，并移除 MySQL 8 不必要 tablespace 权限。

恢复：

```powershell
.\.venv\Scripts\python.exe scripts\restore_database.py --file ..\backups\campus_venue.sql --yes
```

恢复脚本默认只允许 `campus_venue_test/campus_venue_restore_test`；生产恢复必须显式 `--allow-non-test`。恢复覆盖现有表，先确认目标数据库。

实际测试：

1. 备份 `campus_venue_test`，文件 15,030 字节。
2. 删除该库 `reviews` 表。
3. 从备份恢复。
4. 确认 `reviews` 恢复、Alembic 为 `135c8de4f370`、11 张表存在。

应用 `.env` 和根部署 `.env` 不进入 Git，应通过部署密码库单独加密备份；恢复后核对文件权限。

## 故障排查

- 后端 503 `/health/db`：检查 DB 服务、账号、库名和网络。
- 登录后立即 401：检查用户是否 DISABLED、JWT 密钥是否变更、Token 是否过期。
- AI_UNAVAILABLE：检查 AI Key、base URL、模型名、超时；普通预约不依赖 AI。
- 404 管理员页面：直接访问 `/admin/...` 刷新应由 Nginx 回退到 `index.html`。
- 预约 409：时段已被占用或状态已被其他事务修改，刷新后重选。

