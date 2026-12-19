<script setup>
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import VenueDetailDialog from '../../components/VenueDetailDialog.vue'
import {
  createVenue,
  disableVenue,
  getAdminCategories,
  getAdminFacilities,
  getAdminVenue,
  getAdminVenues,
  updateVenue,
} from '../../api'
import {
  shortTime,
  venueStatusLabels,
  venueStatusTypes,
} from '../../utils/venue-labels'

const loading = ref(false)
const errorMessage = ref('')
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const keyword = ref('')
const categoryFilter = ref(null)
const statusFilter = ref('')
const categories = ref([])
const facilities = ref([])
const dialogVisible = ref(false)
const detailVisible = ref(false)
const detailVenue = ref(null)
const editingId = ref(null)
const submitting = ref(false)
const formRef = ref()

const form = reactive({
  category_id: null,
  name: '',
  location: '',
  capacity: 30,
  description: '',
  image_url: '',
  status: 'OPEN',
  open_time: '08:00:00',
  close_time: '22:00:00',
  facility_ids: [],
})

const rules = {
  category_id: [{ required: true, message: '请选择所属分类', trigger: 'change' }],
  name: [{ required: true, message: '请输入场地名称', trigger: 'blur' }],
  location: [{ required: true, message: '请输入所在位置', trigger: 'blur' }],
  capacity: [{ required: true, message: '请输入容纳人数', trigger: 'change' }],
  open_time: [{ required: true, message: '请选择开放开始时间', trigger: 'change' }],
  close_time: [{ required: true, message: '请选择开放结束时间', trigger: 'change' }],
}

async function loadOptions() {
  const [categoryPage, facilityPage] = await Promise.all([
    getAdminCategories({ page: 1, page_size: 100 }),
    getAdminFacilities({ page: 1, page_size: 100 }),
  ])
  categories.value = categoryPage.items
  facilities.value = facilityPage.items
}

async function loadVenues() {
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await getAdminVenues({
      page: page.value,
      page_size: pageSize.value,
      keyword: keyword.value,
      category_id: categoryFilter.value,
      status: statusFilter.value,
      sort_by: 'updated_at_desc',
    })
    items.value = result.items
    total.value = result.total
  } catch (error) {
    errorMessage.value = error.message || '场地加载失败'
  } finally {
    loading.value = false
  }
}

function search() {
  page.value = 1
  loadVenues()
}

function resetFilters() {
  keyword.value = ''
  categoryFilter.value = null
  statusFilter.value = ''
  search()
}

function resetForm() {
  Object.assign(form, {
    category_id: null,
    name: '',
    location: '',
    capacity: 30,
    description: '',
    image_url: '',
    status: 'OPEN',
    open_time: '08:00:00',
    close_time: '22:00:00',
    facility_ids: [],
  })
}

async function openCreate() {
  editingId.value = null
  resetForm()
  await loadOptions()
  dialogVisible.value = true
}

async function openEdit(row) {
  try {
    await loadOptions()
    const venue = await getAdminVenue(row.id)
    editingId.value = venue.id
    Object.assign(form, {
      category_id: venue.category.id,
      name: venue.name,
      location: venue.location,
      capacity: venue.capacity,
      description: venue.description || '',
      image_url: venue.image_url || '',
      status: venue.status,
      open_time: venue.open_time,
      close_time: venue.close_time,
      facility_ids: venue.facilities.map((facility) => facility.id),
    })
    dialogVisible.value = true
  } catch (error) {
    ElMessage.error(error.message || '加载场地失败')
  }
}

async function save() {
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  submitting.value = true
  try {
    const payload = {
      category_id: form.category_id,
      name: form.name.trim(),
      location: form.location.trim(),
      capacity: form.capacity,
      description: form.description.trim() || null,
      image_url: form.image_url.trim() || null,
      status: form.status,
      open_time: form.open_time,
      close_time: form.close_time,
      facility_ids: form.facility_ids,
    }
    if (editingId.value) await updateVenue(editingId.value, payload)
    else await createVenue(payload)
    ElMessage.success(editingId.value ? '场地已更新' : '场地已创建')
    dialogVisible.value = false
    await Promise.all([loadVenues(), loadOptions()])
  } catch (error) {
    ElMessage.error(error.message || '保存场地失败')
  } finally {
    submitting.value = false
  }
}

async function showDetail(row) {
  try {
    detailVenue.value = await getAdminVenue(row.id)
    detailVisible.value = true
  } catch (error) {
    ElMessage.error(error.message || '加载详情失败')
  }
}

async function confirmDisable(row) {
  try {
    await ElMessageBox.confirm(
      `确认停用“${row.name}”吗？场地记录不会被物理删除。`,
      '停用场地',
      { type: 'warning', confirmButtonText: '确认停用', cancelButtonText: '取消' },
    )
    await disableVenue(row.id)
    ElMessage.success('场地已停用')
    await loadVenues()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(error.message || '停用场地失败')
    }
  }
}

onMounted(async () => {
  try {
    await Promise.all([loadOptions(), loadVenues()])
  } catch (error) {
    errorMessage.value = error.message || '初始化场地管理失败'
  }
})
</script>

<template>
  <section class="management-page">
    <div class="page-heading">
      <div>
        <p>VENUE RESOURCES</p>
        <h1>场地管理</h1>
        <span>维护场地资料、开放状态与设施配置。</span>
      </div>
      <el-button type="primary" @click="openCreate">新增场地</el-button>
    </div>

    <el-card shadow="never" class="filter-card">
      <div class="filters">
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索场地名称或位置"
          @keyup.enter="search"
        />
        <el-select v-model="categoryFilter" clearable placeholder="全部分类">
          <el-option
            v-for="category in categories"
            :key="category.id"
            :label="category.name"
            :value="category.id"
          />
        </el-select>
        <el-select v-model="statusFilter" clearable placeholder="全部状态">
          <el-option label="开放" value="OPEN" />
          <el-option label="维护中" value="MAINTENANCE" />
          <el-option label="已停用" value="DISABLED" />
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
      <el-table v-loading="loading" :data="items" empty-text="暂无场地数据">
        <el-table-column prop="name" label="场地名称" min-width="170" />
        <el-table-column label="分类" width="120">
          <template #default="{ row }">{{ row.category.name }}</template>
        </el-table-column>
        <el-table-column prop="location" label="位置" min-width="170" />
        <el-table-column prop="capacity" label="容量" width="85">
          <template #default="{ row }">{{ row.capacity }} 人</template>
        </el-table-column>
        <el-table-column label="开放时段" width="125">
          <template #default="{ row }">
            {{ shortTime(row.open_time) }}—{{ shortTime(row.close_time) }}
          </template>
        </el-table-column>
        <el-table-column label="设施" min-width="170">
          <template #default="{ row }">
            <div v-if="row.facilities.length" class="tag-list">
              <el-tag
                v-for="facility in row.facilities"
                :key="facility.id"
                size="small"
                effect="plain"
              >
                {{ facility.name }}
              </el-tag>
            </div>
            <span v-else>—</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="venueStatusTypes[row.status]">
              {{ venueStatusLabels[row.status] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="showDetail(row)">详情</el-button>
            <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
            <el-button
              link
              type="danger"
              :disabled="row.status === 'DISABLED'"
              @click="confirmDisable(row)"
            >
              停用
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
          @current-change="loadVenues"
        />
      </div>
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="editingId ? '编辑场地' : '新增场地'"
      width="min(720px, 94vw)"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <div class="form-grid">
          <el-form-item label="场地名称" prop="name">
            <el-input v-model="form.name" maxlength="100" placeholder="请输入场地名称" />
          </el-form-item>
          <el-form-item label="所属分类" prop="category_id">
            <el-select v-model="form.category_id" placeholder="请选择分类" style="width: 100%">
              <el-option
                v-for="category in categories"
                :key="category.id"
                :label="category.name"
                :value="category.id"
                :disabled="category.status !== 'ACTIVE'"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="所在位置" prop="location">
            <el-input v-model="form.location" maxlength="100" placeholder="请输入所在位置" />
          </el-form-item>
          <el-form-item label="容纳人数" prop="capacity">
            <el-input-number
              v-model="form.capacity"
              :min="1"
              :max="1000000"
              controls-position="right"
              placeholder="请输入容纳人数"
              style="width: 100%"
            />
          </el-form-item>
          <el-form-item label="开放开始时间" prop="open_time">
            <el-time-picker
              v-model="form.open_time"
              format="HH:mm"
              placeholder="开始时间"
              style="width: 100%"
              value-format="HH:mm:ss"
            />
          </el-form-item>
          <el-form-item label="开放结束时间" prop="close_time">
            <el-time-picker
              v-model="form.close_time"
              format="HH:mm"
              placeholder="结束时间"
              style="width: 100%"
              value-format="HH:mm:ss"
            />
          </el-form-item>
          <el-form-item label="场地状态" prop="status">
            <el-select v-model="form.status" style="width: 100%">
              <el-option label="开放" value="OPEN" />
              <el-option label="维护中" value="MAINTENANCE" />
              <el-option label="已停用" value="DISABLED" />
            </el-select>
          </el-form-item>
          <el-form-item label="场地设施" prop="facility_ids">
            <el-select
              v-model="form.facility_ids"
              multiple
              placeholder="请选择设施"
              style="width: 100%"
            >
              <el-option
                v-for="facility in facilities"
                :key="facility.id"
                :label="facility.name"
                :value="facility.id"
              />
            </el-select>
          </el-form-item>
        </div>
        <el-form-item label="场地描述" prop="description">
          <el-input
            v-model="form.description"
            maxlength="2000"
            placeholder="请输入场地描述"
            show-word-limit
            type="textarea"
            :rows="3"
          />
        </el-form-item>
        <el-form-item label="图片地址" prop="image_url">
          <el-input
            v-model="form.image_url"
            maxlength="255"
            placeholder="选填，图片 URL"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <VenueDetailDialog v-model="detailVisible" :venue="detailVenue" />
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
  grid-template-columns: minmax(220px, 1fr) 170px 150px auto auto;
  gap: 12px;
}

.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 18px;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 18px;
}

.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

@media (max-width: 800px) {
  .filters,
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>

