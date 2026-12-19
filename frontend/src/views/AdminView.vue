<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { getAdminDashboard } from '../api'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const authStore = useAuthStore()
const loading = ref(true)
const result = ref(null)
const errorMessage = ref('')

async function loadDashboard() {
  loading.value = true
  errorMessage.value = ''
  try {
    result.value = await getAdminDashboard()
  } catch (error) {
    if (error.status === 401 || !authStore.isAuthenticated) {
      await router.replace({ name: 'login', query: { redirect: '/admin' } })
    } else if (error.status === 403) {
      await router.replace({ name: 'forbidden' })
    } else {
      errorMessage.value = error.message || '管理员验证失败'
    }
  } finally {
    loading.value = false
  }
}

onMounted(loadDashboard)
</script>

<template>
  <section class="admin-page">
    <div class="page-heading">
      <p>ADMIN ACCESS</p>
      <h1>管理员权限验证</h1>
      <span>此页面和接口都要求当前数据库账号具备 ADMIN 角色。</span>
    </div>

    <el-skeleton v-if="loading" :rows="4" animated />
    <el-alert
      v-else-if="errorMessage"
      :title="errorMessage"
      type="error"
      :closable="false"
      show-icon
    />
    <el-card v-else-if="result" shadow="never" class="result-card">
      <el-result
        icon="success"
        title="后端管理员权限检查通过"
        :sub-title="result.message"
      >
        <template #extra>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="管理员账号">
              {{ result.user.username }}
            </el-descriptions-item>
            <el-descriptions-item label="角色代码">
              {{ result.user.role.code }}
            </el-descriptions-item>
            <el-descriptions-item label="用户编号">
              {{ result.user.id }}
            </el-descriptions-item>
            <el-descriptions-item label="账号状态">
              {{ result.user.status }}
            </el-descriptions-item>
          </el-descriptions>
        </template>
      </el-result>
    </el-card>
  </section>
</template>

<style scoped>
.admin-page {
  min-height: 480px;
}

.page-heading {
  margin-bottom: 28px;
}

.page-heading p {
  margin: 0 0 8px;
  color: #0d9488;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.13em;
}

.page-heading h1 {
  margin: 0 0 10px;
  color: #16315c;
  font-size: clamp(32px, 5vw, 48px);
}

.page-heading span {
  color: #64748b;
}

.result-card {
  border: 1px solid #e4ebf4;
  border-radius: 20px;
}
</style>

