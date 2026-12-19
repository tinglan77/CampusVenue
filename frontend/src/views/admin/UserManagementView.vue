<script setup>
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  getAdminUser,
  getAdminUsers,
  updateAdminUserRole,
  updateAdminUserStatus,
} from '../../api'
import { useAuthStore } from '../../stores/auth'
import { formatCampusDateTime } from '../../utils/campus-time'

const authStore = useAuthStore()
const loading = ref(false)
const errorMessage = ref('')
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(12)
const keyword = ref('')
const roleCode = ref('')
const status = ref('')
const detailVisible = ref(false)
const detailLoading = ref(false)
const detail = ref(null)
const actionLoadingId = ref(null)

async function loadUsers() {
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await getAdminUsers({
      page: page.value,
      page_size: pageSize.value,
      keyword: keyword.value,
      role_code: roleCode.value,
      status: status.value,
    })
    items.value = result.items
    total.value = result.total
  } catch (error) {
    errorMessage.value = error.message || '用户列表加载失败'
  } finally {
    loading.value = false
  }
}

function search() {
  page.value = 1
  loadUsers()
}

function resetFilters() {
  keyword.value = ''
  roleCode.value = ''
  status.value = ''
  search()
}

async function showDetail(row) {
  detailVisible.value = true
  detailLoading.value = true
  detail.value = null
  try {
    detail.value = await getAdminUser(row.id)
  } catch (error) {
    ElMessage.error(error.message || '用户详情加载失败')
    detailVisible.value = false
  } finally {
    detailLoading.value = false
  }
}

async function toggleStatus(row) {
  const targetStatus = row.status === 'ACTIVE' ? 'DISABLED' : 'ACTIVE'
  try {
    let impact = ''
    if (targetStatus === 'DISABLED') {
      const info = await getAdminUser(row.id)
      const stats = info.reservation_stats
      impact =
        `该用户当前待审核 ${stats.pending} 条、已通过 ${stats.approved} 条预约。` +
        '停用不会删除或自动取消预约，但用户将无法登录，已有 Token 也会失效。'
    }
    await ElMessageBox.confirm(
      impact || `确认启用用户“${row.username}”吗？`,
      targetStatus === 'DISABLED' ? '停用用户' : '启用用户',
      {
        type: 'warning',
        confirmButtonText: targetStatus === 'DISABLED' ? '确认停用' : '确认启用',
        cancelButtonText: '取消',
      },
    )
    actionLoadingId.value = row.id
    await updateAdminUserStatus(row.id, targetStatus)
    ElMessage.success(targetStatus === 'DISABLED' ? '用户已停用' : '用户已启用')
    await loadUsers()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(error.message || '修改账号状态失败')
    }
  } finally {
    actionLoadingId.value = null
  }
}

async function changeRole(row) {
  const targetRole = row.role.code === 'ADMIN' ? 'USER' : 'ADMIN'
  try {
    await ElMessageBox.confirm(
      `确认将“${row.username}”的角色调整为${targetRole === 'ADMIN' ? '管理员' : '普通用户'}吗？`,
      '调整角色',
      {
        type: 'warning',
        confirmButtonText: '确认调整',
        cancelButtonText: '取消',
      },
    )
    actionLoadingId.value = row.id
    await updateAdminUserRole(row.id, targetRole)
    ElMessage.success('用户角色已更新，对方下一次请求将使用新角色')
    await loadUsers()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(error.message || '调整角色失败')
    }
  } finally {
    actionLoadingId.value = null
  }
}

onMounted(loadUsers)
</script>

<template>
  <section class="management-page">
    <div class="page-heading">
      <div>
        <p>USER OPERATIONS</p>
        <h1>用户管理</h1>
        <span>管理账号启用状态与 USER/ADMIN 角色，不物理删除历史用户。</span>
      </div>
    </div>

    <el-card shadow="never" class="filter-card">
      <div class="filters">
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索用户名、姓名或学号"
          @keyup.enter="search"
        />
        <el-select v-model="roleCode" clearable placeholder="全部角色">
          <el-option label="普通用户" value="USER" />
          <el-option label="管理员" value="ADMIN" />
        </el-select>
        <el-select v-model="status" clearable placeholder="全部状态">
          <el-option label="启用" value="ACTIVE" />
          <el-option label="停用" value="DISABLED" />
        </el-select>
        <el-button type="primary" @click="search">查询</el-button>
        <el-button @click="resetFilters">重置</el-button>
      </div>
    </el-card>

    <el-alert
      v-if="errorMessage"
      :title="errorMessage"
      type="error"
      :closable="false"
      show-icon
    />
    <el-card v-else shadow="never" class="table-card">
      <el-table v-loading="loading" :data="items" empty-text="暂无用户数据">
        <el-table-column prop="id" label="ID" width="75" />
        <el-table-column label="用户" min-width="190">
          <template #default="{ row }">
            <strong>{{ row.real_name || row.username }}</strong>
            <div class="sub-line">{{ row.username }}</div>
          </template>
        </el-table-column>
        <el-table-column prop="student_no" label="学号" min-width="140">
          <template #default="{ row }">{{ row.student_no || '—' }}</template>
        </el-table-column>
        <el-table-column label="角色" width="105">
          <template #default="{ row }">
            <el-tag :type="row.role.code === 'ADMIN' ? 'warning' : 'info'">
              {{ row.role.name }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="95">
          <template #default="{ row }">
            <el-tag :type="row.status === 'ACTIVE' ? 'success' : 'danger'">
              {{ row.status === 'ACTIVE' ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="注册时间" min-width="170">
          <template #default="{ row }">
            {{ formatCampusDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="250" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="showDetail(row)">详情</el-button>
            <el-button
              link
              :type="row.status === 'ACTIVE' ? 'danger' : 'success'"
              :disabled="row.id === authStore.user?.id"
              :loading="actionLoadingId === row.id"
              @click="toggleStatus(row)"
            >
              {{ row.status === 'ACTIVE' ? '停用' : '启用' }}
            </el-button>
            <el-button
              link
              type="primary"
              :disabled="row.id === authStore.user?.id"
              :loading="actionLoadingId === row.id"
              @click="changeRole(row)"
            >
              {{ row.role.code === 'ADMIN' ? '设为普通用户' : '设为管理员' }}
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pagination">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="loadUsers"
        />
      </div>
    </el-card>

    <el-dialog v-model="detailVisible" title="用户详情" width="min(680px, 92vw)">
      <el-skeleton v-if="detailLoading" :rows="6" animated />
      <el-descriptions v-else-if="detail" :column="2" border>
        <el-descriptions-item label="用户编号">#{{ detail.id }}</el-descriptions-item>
        <el-descriptions-item label="账号">{{ detail.username }}</el-descriptions-item>
        <el-descriptions-item label="姓名">{{ detail.real_name || '未填写' }}</el-descriptions-item>
        <el-descriptions-item label="学号">{{ detail.student_no || '未填写' }}</el-descriptions-item>
        <el-descriptions-item label="角色">{{ detail.role.name }}</el-descriptions-item>
        <el-descriptions-item label="状态">{{ detail.status }}</el-descriptions-item>
        <el-descriptions-item label="邮箱">{{ detail.email || '未填写' }}</el-descriptions-item>
        <el-descriptions-item label="手机号">{{ detail.phone || '未填写' }}</el-descriptions-item>
        <el-descriptions-item label="预约总数">
          {{ detail.reservation_stats.total }}
        </el-descriptions-item>
        <el-descriptions-item label="待审核">
          {{ detail.reservation_stats.pending }}
        </el-descriptions-item>
        <el-descriptions-item label="已通过">
          {{ detail.reservation_stats.approved }}
        </el-descriptions-item>
        <el-descriptions-item label="已完成">
          {{ detail.reservation_stats.completed }}
        </el-descriptions-item>
        <el-descriptions-item label="已拒绝">
          {{ detail.reservation_stats.rejected }}
        </el-descriptions-item>
        <el-descriptions-item label="已取消">
          {{ detail.reservation_stats.cancelled }}
        </el-descriptions-item>
      </el-descriptions>
    </el-dialog>
  </section>
</template>

<style scoped>
.management-page { display: grid; gap: 18px; }
.page-heading p { margin: 0 0 8px; color: #0d9488; font-size: 12px; font-weight: 800; letter-spacing: 0.13em; }
.page-heading h1 { margin: 0 0 8px; color: #16315c; font-size: 36px; }
.page-heading span { color: #64748b; }
.filter-card, .table-card { border: 1px solid #e4ebf4; border-radius: 18px; }
.filters { display: grid; grid-template-columns: minmax(240px, 1fr) 150px 150px auto auto; gap: 10px; }
.sub-line { margin-top: 4px; color: #7b8aa0; font-size: 13px; }
.pagination { display: flex; justify-content: flex-end; margin-top: 18px; }
@media (max-width: 720px) { .filters { grid-template-columns: 1fr; } }
</style>

