# 场地资源管理模块

场地资源模块提供分类、设施、场地和场地设施关联的完整后端及 Vue 管理页面。它依赖已完成的认证与管理员权限，不实现预约、时段冲突、审核或评价。

## 关系与状态

```text
VenueCategory 1 ───── N Venue
Venue M ───── N Facility
       通过 venue_facilities
```

- 分类是场地的类别字典，例如教室、会议室和体育场地。
- 设施是可复用的设备字典，例如投影仪、白板和空调；同一设施可以被多个场地使用。
- 场地是一项真实可管理的空间资源，必须属于一个分类。
- `venue_facilities` 是连接的中间表。它的复合主键 `(venue_id, facility_id)` 防止同一设施重复关联到同一场地；删除一条关联只断开关系，不删除设施或场地。

分类状态：

- `ACTIVE`：启用，可被管理员选择，也允许其开放场地出现在公开列表。
- `DISABLED`：停用，不出现在公开分类列表；管理员仍可查看和处理其历史场地。

场地状态：

- `OPEN`：开放，且所属分类启用时才公开。
- `MAINTENANCE`：维护中，仅管理员可见。
- `DISABLED`：已停用，仅管理员可见并保留历史关系。

## 数据库表

### `venue_categories`

- `id INTEGER` 主键、自增。
- `name VARCHAR(50)` 非空、唯一。
- `description VARCHAR(255)` 可空。
- `sort_order INTEGER` 非空、默认 0、必须大于等于 0。
- `status VARCHAR(20)` 非空、默认 `ACTIVE`，检查约束只允许 `ACTIVE/DISABLED`。

### `facilities`

- `id INTEGER` 主键、自增。
- `name VARCHAR(50)` 非空、唯一。
- `description VARCHAR(255)` 可空。

### `venues`

- `id INTEGER` 主键、自增。
- `category_id INTEGER` 非空，外键指向 `venue_categories.id`，删除策略 `RESTRICT`。
- `name VARCHAR(100)`、`location VARCHAR(100)` 非空。
- `capacity INTEGER` 非空，检查约束 `capacity > 0`。
- `description TEXT`、`image_url VARCHAR(255)` 可空。
- `status VARCHAR(20)` 非空、默认 `OPEN`，检查约束只允许三种状态。
- `open_time TIME`、`close_time TIME` 非空，检查约束 `open_time < close_time`。
- `created_at DATETIME`、`updated_at DATETIME` 非空。

索引包括分类外键索引、设施外键索引，以及组合索引 `ix_venues_status_category(status, category_id)`；分页查询按创建时间、更新时间、容量或名称的固定白名单排序。

### `venue_facilities`

- `venue_id INTEGER`、`facility_id INTEGER` 组成复合主键。
- 两个字段分别是指向 `venues` 和 `facilities` 的外键，删除策略均为 `RESTRICT`。
- `facility_id` 单独建立索引，支持按设施筛选场地和统计使用情况。

## 删除策略

- 分类仍被任何场地引用时，DELETE 返回 HTTP 409；管理员可先将分类改为 `DISABLED`。
- 设施仍被任何场地关联时，DELETE 返回 HTTP 409；先从场地中移除关联后才允许删除。
- 场地 DELETE 不删除数据库行，而是把状态改为 `DISABLED`，同时保留设施关联。这为后续预约历史提供稳定外键对象。
- 关联更新通过整体替换场地设施 ID 集合完成，不存在重复行。

## 接口清单

公开读取接口允许任何访问者查询，但只返回开放场地及其启用分类：

| 方法 | 路径 | 用途 |
|---|---|---|
| GET | `/api/v1/categories` | 启用的分类列表 |
| GET | `/api/v1/facilities` | 被公开开放场地使用的设施 |
| GET | `/api/v1/venues` | 公开场地分页、关键词、分类、设施与白名单排序 |
| GET | `/api/v1/venues/{id}` | 公开场地详情；非开放或分类停用返回 404 |

管理员接口全部使用 `require_admin()`：

| 方法 | 路径 | 用途 |
|---|---|---|
| GET/POST | `/api/v1/admin/categories` | 查询或创建分类 |
| GET/PATCH/DELETE | `/api/v1/admin/categories/{id}` | 详情、修改、受保护删除 |
| GET/POST | `/api/v1/admin/facilities` | 查询使用数量或创建设施 |
| GET/PATCH/DELETE | `/api/v1/admin/facilities/{id}` | 使用场地详情、修改、受保护删除 |
| GET/POST | `/api/v1/admin/venues` | 管理员分页查询或创建场地 |
| GET/PATCH/DELETE | `/api/v1/admin/venues/{id}` | 详情、修改或逻辑停用 |
| PUT | `/api/v1/admin/venues/{id}/facilities` | 替换场地设施 ID 集合 |

场地列表支持 `page`、`page_size`、`keyword`、`category_id`、`facility_id`；管理员额外支持 `status`。关键词同时匹配场地名称和位置。所有字段由 Pydantic 校验，数据库检查和约束承担最终保护。

## 前端页面

- `/venues`：所有登录用户可访问的公开场地卡片、搜索、分类/设施筛选、排序、分页和详情。
- `/admin/categories`：管理员分类表格、新增、编辑、状态及受保护删除。
- `/admin/facilities`：管理员设施表格、新增、编辑、使用数量、使用场地详情和删除。
- `/admin/venues`：管理员搜索、分类/状态筛选、分页、新增、编辑、设施多选、详情和逻辑停用。

这些路由沿用已有认证守卫；普通用户进入任意 `/admin/...` 资源页面会转到无权限页。页面隐藏和路由拦截只用于体验，所有写操作最终由后端管理员依赖判断。

## 演示数据

从 `backend` 目录执行：

```powershell
.\.venv\Scripts\python.exe scripts\init_demo_data.py init
```

脚本按名称查找或补齐 3 个分类、6 个设施、3 个演示场地及关联；重复执行不会产生重复场地或重复关联，也不会修改已有用户。清理命令：

```powershell
.\.venv\Scripts\python.exe scripts\init_demo_data.py cleanup
```

清理只删除名称以“演示：”开头的三个场地及其关联；分类和设施只有在没有其他场地引用时才删除。

