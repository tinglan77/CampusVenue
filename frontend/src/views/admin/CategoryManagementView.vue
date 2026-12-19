<script setup>
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  createCategory,
  deleteCategory as removeCategory,
  getAdminCategories,
  updateCategory,
} from '../../api'
import { categoryStatusLabels } from '../../utils/venue-labels'

const loading = ref(false)
const errorMessage = ref('')
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const keyword = ref('')
const status = ref('')
const dialogVisible = ref(false)
const editingId = ref(null)
const submitting = ref(false)
const formRef = ref()
const form = reactive({
  name: '',
  description: '',
  sort_order: 0,
  status: 'ACTIVE',
})
const rules = {
  name: [{ required: true, message: '请输入分类名称', trigger: 'blur' }],
  sort_order: [{ required: true, message: '请输入排序值', trigger: 'change' }],
}

async function loadCategories() {
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await getAdminCategories({
      page: page.value,
      page_size: pageSize.value,
      keyword: keyword.value,
      status: status.value,
    })
    items.value = result.items
    total.value = result.total
  } catch (error) {
    errorMessage.value = error.message || '分类加载失败'
  } finally {
    loading.value = false
  }
}

function search() {
  page.value = 1
  loadCategories()
}

function resetFilters() {
  keyword.value = ''
  status.value = ''
  search()
}

function openCreate() {
  editingId.value = null
  Object.assign(form, {
    name: '',
    description: '',
    sort_order: 0,
    status: 'ACTIVE',
  })
  dialogVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id
  Object.assign(form, {
    name: row.name,
    description: row.description || '',
    sort_order: row.sort_order,
    status: row.status,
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
      sort_order: form.sort_order,
      status: form.status,
    }
    if (editingId.value) await updateCategory(editingId.value, payload)
    else await createCategory(payload)
    ElMessage.success(editingId.value ? '分类已更新' : '分类已创建')
    dialogVisible.value = false
    await loadCategories()
  } catch (error) {
    ElMessage.error(error.message || '保存分类失败')
  } finally {
    submitting.value = false
  }
}

async function confirmDelete(row) {
  try {
    await ElMessageBox.confirm(
      `确认删除未被使用的分类“${row.name}”吗？`,
      '删除分类',
      { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' },
    )
    await removeCategory(row.id)
    ElMessage.success('分类已删除')
    if (items.value.length === 1 && page.value > 1) page.value -= 1
    await loadCategories()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(error.message || '删除分类失败')
    }
  }
}

onMounted(loadCategories)
</script>

<template>
  <section class="management-page">
    <div class="page-heading">
      <div>
        <p>VENUE CATEGORIES</p>
        <h1>场地分类管理</h1>
        <span>维护教室、会议室、体育场地等资源类别。</span>
      </div>
      <el-button type="primary" @click="openCreate">新增分类</el-button>
    </div>

    <el-card shadow="never" class="filter-card">
      <div class="filters">
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索分类名称"
          @keyup.enter="search"
        />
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
      <el-table v-loading="loading" :data="items" empty-text="暂无分类数据">
        <el-table-column prop="name" label="分类名称" min-width="140" />
        <el-table-column prop="description" label="描述" min-width="220">
          <template #default="{ row }">{{ row.description || '—' }}</template>
        </el-table-column>
        <el-table-column prop="sort_order" label="排序" width="90" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.status === 'ACTIVE' ? 'success' : 'info'">
              {{ categoryStatusLabels[row.status] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="170" fixed="right">
          <template #default="{ row }">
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
          @current-change="loadCategories"
        />
      </div>
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑分类' : '新增分类'"
      width="min(520px, 92vw)"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="分类名称" prop="name">
          <el-input v-model="form.name" maxlength="50" placeholder="请输入分类名称" />
        </el-form-item>
        <el-form-item label="分类描述" prop="description">
          <el-input
            v-model="form.description"
            maxlength="255"
            placeholder="请输入分类描述"
            show-word-limit
            type="textarea"
            :rows="3"
          />
        </el-form-item>
        <el-form-item label="排序值" prop="sort_order">
          <el-input-number v-model="form.sort_order" :min="0" :max="9999" />
        </el-form-item>
        <el-form-item label="分类状态" prop="status">
          <el-radio-group v-model="form.status">
            <el-radio value="ACTIVE">启用</el-radio>
            <el-radio value="DISABLED">停用</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="save">保存</el-button>
      </template>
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
  grid-template-columns: minmax(200px, 1fr) 170px auto auto;
  gap: 12px;
}

.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 18px;
}

@media (max-width: 720px) {
  .filters {
    grid-template-columns: 1fr;
  }
}
</style>

