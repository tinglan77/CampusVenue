<script setup>
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  createFacility,
  deleteFacility as removeFacility,
  getAdminFacilities,
  getAdminFacility,
  updateFacility,
} from '../../api'
import { venueStatusLabels } from '../../utils/venue-labels'

const loading = ref(false)
const errorMessage = ref('')
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const keyword = ref('')
const dialogVisible = ref(false)
const usageVisible = ref(false)
const usageDetail = ref(null)
const editingId = ref(null)
const submitting = ref(false)
const formRef = ref()
const form = reactive({ name: '', description: '' })
const rules = {
  name: [{ required: true, message: '请输入设施名称', trigger: 'blur' }],
}

async function loadFacilities() {
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await getAdminFacilities({
      page: page.value,
      page_size: pageSize.value,
      keyword: keyword.value,
    })
    items.value = result.items
    total.value = result.total
  } catch (error) {
    errorMessage.value = error.message || '设施加载失败'
  } finally {
    loading.value = false
  }
}

function search() {
  page.value = 1
  loadFacilities()
}

function openCreate() {
  editingId.value = null
  Object.assign(form, { name: '', description: '' })
  dialogVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id
  Object.assign(form, {
    name: row.name,
    description: row.description || '',
  })
  dialogVisible.value = true
}

async function save() {
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  submitting.value = true
  try {
    const payload = {
      name: form.name.trim(),
      description: form.description.trim() || null,
    }
    if (editingId.value) await updateFacility(editingId.value, payload)
    else await createFacility(payload)
    ElMessage.success(editingId.value ? '设施已更新' : '设施已创建')
    dialogVisible.value = false
    await loadFacilities()
  } catch (error) {
    ElMessage.error(error.message || '保存设施失败')
  } finally {
    submitting.value = false
  }
}

async function showUsage(row) {
  try {
    usageDetail.value = await getAdminFacility(row.id)
    usageVisible.value = true
  } catch (error) {
    ElMessage.error(error.message || '加载设施使用情况失败')
  }
}

async function confirmDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确认删除未被场地使用的设施“${row.name}”吗？`,
      '删除设施',
      { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' },
    )
    await removeFacility(row.id)
    ElMessage.success('设施已删除')
    if (items.value.length === 1 && page.value > 1) page.value -= 1
    await loadFacilities()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(error.message || '删除设施失败')
    }
  }
}

onMounted(loadFacilities)
</script>

<template>
  <section class="management-page">
    <div class="page-heading">
      <div>
        <p>FACILITY DICTIONARY</p>
        <h1>设施管理</h1>
        <span>维护投影仪、白板、空调等可复用设施字典。</span>
      </div>
      <el-button type="primary" @click="openCreate">新增设施</el-button>
    </div>

    <el-card shadow="never" class="filter-card">
      <div class="filters">
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索设施名称"
          @keyup.enter="search"
        />
        <el-button type="primary" @click="search">查询</el-button>
        <el-button
          @click="
            keyword = '';
            search()
          "
        >
          重置
        </el-button>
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
      <el-table v-loading="loading" :data="items" empty-text="暂无设施数据">
        <el-table-column prop="name" label="设施名称" min-width="150" />
        <el-table-column prop="description" label="设施说明" min-width="240">
          <template #default="{ row }">{{ row.description || '—' }}</template>
        </el-table-column>
        <el-table-column label="使用场地" width="120">
          <template #default="{ row }">
            <el-tag :type="row.venue_count ? 'warning' : 'info'" effect="plain">
              {{ row.venue_count }} 个场地
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="showUsage(row)">
              使用情况
            </el-button>
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button link type="danger" @click="confirmDelete(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pagination">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="loadFacilities"
        />
      </div>
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑设施' : '新增设施'"
      width="min(520px, 92vw)"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="设施名称" prop="name">
          <el-input v-model="form.name" maxlength="50" placeholder="请输入设施名称" />
        </el-form-item>
        <el-form-item label="设施说明" prop="description">
          <el-input
            v-model="form.description"
            maxlength="255"
            placeholder="请输入设施说明"
            show-word-limit
            type="textarea"
            :rows="3"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="usageVisible"
      :title="`${usageDetail?.name || '设施'}的使用情况`"
      width="min(560px, 92vw)"
    >
      <el-empty
        v-if="usageDetail && !usageDetail.used_by_venues.length"
        description="该设施暂未被任何场地使用"
      />
      <el-table v-else :data="usageDetail?.used_by_venues || []">
        <el-table-column prop="name" label="场地名称" />
        <el-table-column label="状态" width="110">
          <template #default="{ row }">
            {{ venueStatusLabels[row.status] || row.status }}
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>
  </section>
</template>

<style scoped>
.management-page {
  display: grid;
  gap: 18px;
}

.page-heading {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
}

.page-heading p {
  margin: 0 0 8px;
  color: #0d9488;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.13em;
}

.page-heading h1 {
  margin: 0 0 8px;
  color: #16315c;
  font-size: 36px;
}

.page-heading span {
  color: #64748b;
}

.filter-card,
.table-card {
  border: 1px solid #e4ebf4;
  border-radius: 18px;
}

.filters {
  display: grid;
  grid-template-columns: minmax(220px, 1fr) auto auto;
  gap: 12px;
}

.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 18px;
}

@media (max-width: 640px) {
  .filters {
    grid-template-columns: 1fr;
  }
}
</style>

