<script setup>
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  archiveNotice,
  createNotice,
  deleteNotice,
  getAdminNotices,
  publishNotice,
  unpublishNotice,
  updateNotice,
} from '../../api'
import { formatCampusDateTime } from '../../utils/campus-time'

const statusLabels = { DRAFT: '草稿', PUBLISHED: '已发布', ARCHIVED: '已归档' }
const statusTypes = { DRAFT: 'info', PUBLISHED: 'success', ARCHIVED: 'warning' }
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
const form = reactive({ title: '', content: '' })
const rules = {
  title: [{ required: true, message: '请输入公告标题', trigger: 'blur' }],
  content: [{ required: true, message: '请输入公告正文', trigger: 'blur' }],
}

async function loadNotices() {
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await getAdminNotices({
      page: page.value,
      page_size: pageSize.value,
      keyword: keyword.value,
      status: status.value,
    })
    items.value = result.items
    total.value = result.total
  } catch (error) {
    errorMessage.value = error.message || '公告加载失败'
  } finally {
    loading.value = false
  }
}

function search() {
  page.value = 1
  loadNotices()
}

function openCreate() {
  editingId.value = null
  Object.assign(form, { title: '', content: '' })
  dialogVisible.value = true
}

function openEdit(row) {
  editingId.value = row.id
  Object.assign(form, { title: row.title, content: row.content })
  dialogVisible.value = true
}

async function save() {
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  submitting.value = true
  try {
    const payload = { title: form.title.trim(), content: form.content.trim() }
    if (editingId.value) await updateNotice(editingId.value, payload)
    else await createNotice(payload)
    ElMessage.success(editingId.value ? '公告已更新' : '草稿已创建')
    dialogVisible.value = false
    await loadNotices()
  } catch (error) {
    ElMessage.error(error.message || '保存公告失败')
  } finally {
    submitting.value = false
  }
}

async function runAction(row, action, label) {
  try {
    await ElMessageBox.confirm(`确认${label}公告“${row.title}”吗？`, `${label}公告`, {
      type: 'warning',
      confirmButtonText: `确认${label}`,
      cancelButtonText: '取消',
    })
    if (action === 'publish') await publishNotice(row.id)
    else if (action === 'unpublish') await unpublishNotice(row.id)
    else if (action === 'archive') await archiveNotice(row.id)
    else await deleteNotice(row.id)
    ElMessage.success(`公告已${label}`)
    await loadNotices()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(error.message || `${label}公告失败`)
    }
  }
}

onMounted(loadNotices)
</script>

<template>
  <section class="notice-admin-page">
    <div class="page-heading">
      <div>
        <p>NOTICE MANAGEMENT</p>
        <h1>公告管理</h1>
        <span>通过草稿、发布、撤回和归档管理校园公告。</span>
      </div>
      <el-button type="primary" @click="openCreate">新建草稿</el-button>
    </div>

    <el-card shadow="never" class="filter-card">
      <div class="filters">
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索公告标题"
          @keyup.enter="search"
        />
        <el-select v-model="status" clearable placeholder="全部状态">
          <el-option label="草稿" value="DRAFT" />
          <el-option label="已发布" value="PUBLISHED" />
          <el-option label="已归档" value="ARCHIVED" />
        </el-select>
        <el-button type="primary" @click="search">查询</el-button>
      </div>
    </el-card>

    <el-alert v-if="errorMessage" :title="errorMessage" type="error" :closable="false" />
    <el-card v-else shadow="never" class="table-card">
      <el-table v-loading="loading" :data="items" empty-text="暂无公告">
        <el-table-column prop="id" label="ID" width="75" />
        <el-table-column prop="title" label="标题" min-width="220" />
        <el-table-column label="状态" width="105">
          <template #default="{ row }">
            <el-tag :type="statusTypes[row.status]">{{ statusLabels[row.status] }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="创建人" width="130">
          <template #default="{ row }">{{ row.creator.username }}</template>
        </el-table-column>
        <el-table-column label="发布时间" min-width="170">
          <template #default="{ row }">
            {{ row.published_at ? formatCampusDateTime(row.published_at) : '—' }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="290" fixed="right">
          <template #default="{ row }">
            <el-button
              link
              type="primary"
              :disabled="row.status === 'ARCHIVED'"
              @click="openEdit(row)"
            >
              编辑
            </el-button>
            <el-button
              v-if="row.status === 'DRAFT'"
              link
              type="success"
              @click="runAction(row, 'publish', '发布')"
            >
              发布
            </el-button>
            <el-button
              v-if="row.status === 'PUBLISHED'"
              link
              type="warning"
              @click="runAction(row, 'unpublish', '撤回')"
            >
              撤回
            </el-button>
            <el-button
              v-if="row.status !== 'ARCHIVED'"
              link
              type="info"
              @click="runAction(row, 'archive', '归档')"
            >
              归档
            </el-button>
            <el-button
              v-if="row.status === 'DRAFT'"
              link
              type="danger"
              @click="runAction(row, 'delete', '删除')"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pagination">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="loadNotices"
        />
      </div>
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑公告' : '新建公告草稿'"
      width="min(680px, 92vw)"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="公告标题" prop="title">
          <el-input v-model="form.title" maxlength="200" placeholder="请输入公告标题" show-word-limit />
        </el-form-item>
        <el-form-item label="公告正文" prop="content">
          <el-input
            v-model="form.content"
            maxlength="20000"
            placeholder="请输入公告正文，内容按纯文本展示"
            show-word-limit
            type="textarea"
            :rows="9"
          />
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
.notice-admin-page { display: grid; gap: 18px; }
.page-heading { display: flex; align-items: flex-end; justify-content: space-between; }
.page-heading p { margin: 0 0 8px; color: #0d9488; font-size: 12px; font-weight: 800; letter-spacing: 0.13em; }
.page-heading h1 { margin: 0 0 8px; color: #16315c; font-size: 36px; }
.page-heading span { color: #64748b; }
.filter-card, .table-card { border: 1px solid #e4ebf4; border-radius: 18px; }
.filters { display: grid; grid-template-columns: minmax(240px, 1fr) 160px auto; gap: 10px; }
.pagination { display: flex; justify-content: flex-end; margin-top: 18px; }
@media (max-width: 680px) { .filters { grid-template-columns: 1fr; } }
</style>

