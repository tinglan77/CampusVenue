<script setup>
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  approveAdminReservation,
  completeAdminReservation,
  getAdminCategories,
  getAdminReservation,
  getAdminReservations,
  getAdminVenues,
  rejectAdminReservation,
} from '../../api'
import { formatCampusDateTime } from '../../utils/campus-time'
import {
  reservationStatusLabels,
  reservationStatusTypes,
  shortTime,
} from '../../utils/venue-labels'

const loading = ref(false)
const errorMessage = ref('')
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const status = ref('PENDING')
const keyword = ref('')
const venueId = ref(null)
const categoryId = ref(null)
const dateFrom = ref('')
const dateTo = ref('')
const categories = ref([])
const venues = ref([])
const detailVisible = ref(false)
const detail = ref(null)
const detailLoading = ref(false)
const actionVisible = ref(false)
const actionMode = ref('approve')
const actionTarget = ref(null)
const actionComment = ref('')
const actionError = ref('')
const submitting = ref(false)
const currentTimestamp = ref(Date.now())

async function loadOptions() {
  const [categoryPage, venuePage] = await Promise.all([
    getAdminCategories({ page: 1, page_size: 100 }),
    getAdminVenues({ page: 1, page_size: 100 }),
  ])
  categories.value = categoryPage.items
  venues.value = venuePage.items
}

async function loadReservations() {
  currentTimestamp.value = Date.now()
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await getAdminReservations({
      page: page.value,
      page_size: pageSize.value,
      status: status.value || 'ALL',
      keyword: keyword.value,
      venue_id: venueId.value,
      category_id: categoryId.value,
      date_from: dateFrom.value,
      date_to: dateTo.value,
      sort_by: 'pending_first',
    })
    items.value = result.items
    total.value = result.total
  } catch (error) {
    errorMessage.value = error.message || '预约列表加载失败'
  } finally {
    loading.value = false
  }
}

function canComplete(row) {
  return (
    row.status === 'APPROVED' &&
    new Date(row.end_at).getTime() <= currentTimestamp.value
  )
}

async function confirmComplete(row) {
  try {
    await ElMessageBox.confirm(
      `确认将“${row.venue.name}”的这条已批准预约标记为已完成吗？`,
      '完成预约',
      {
        type: 'warning',
        confirmButtonText: '确认完成',
        cancelButtonText: '取消',
      },
    )
    const response = await completeAdminReservation(row.id)
    ElMessage.success('预约已标记为完成')
    if (detailVisible.value && detail.value?.id === response.id) {
      detail.value = response
    }
    await loadReservations()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(error.message || '完成预约失败')
      await loadReservations()
    }
  }
}

function search() {
  page.value = 1
  loadReservations()
}

function resetFilters() {
  status.value = 'PENDING'
  keyword.value = ''
  venueId.value = null
  categoryId.value = null
  dateFrom.value = ''
  dateTo.value = ''
  search()
}

async function showDetail(row) {
  detailVisible.value = true
  detailLoading.value = true
  detail.value = null
  try {
    detail.value = await getAdminReservation(row.id)
  } catch (error) {
    ElMessage.error(error.message || '预约详情加载失败')
    detailVisible.value = false
  } finally {
    detailLoading.value = false
  }
}

function openAction(row, mode) {
  actionMode.value = mode
  actionTarget.value = row
  actionComment.value = ''
  actionError.value = ''
  actionVisible.value = true
}

async function submitAction() {
  const comment = actionComment.value.trim()
  if (actionMode.value === 'reject' && !comment) {
    actionError.value = '拒绝预约必须填写明确的拒绝原因'
    return
  }
  if (comment.length > 500) {
    actionError.value = '审核意见不能超过 500 个字符'
    return
  }

  submitting.value = true
  actionError.value = ''
  try {
    const response =
      actionMode.value === 'approve'
        ? await approveAdminReservation(actionTarget.value.id, comment || null)
        : await rejectAdminReservation(actionTarget.value.id, comment)
    ElMessage.success(
      actionMode.value === 'approve'
        ? '预约已批准'
        : '预约已拒绝，时段已释放',
    )
    actionVisible.value = false
    if (detailVisible.value && detail.value?.id === response.id) {
      detail.value = response
    }
    await loadReservations()
  } catch (error) {
    actionError.value =
      error.status === 409
        ? '该预约已被其他操作处理，请刷新后查看最新状态'
        : error.message || '审核操作失败'
    ElMessage.error(actionError.value)
    await loadReservations()
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  try {
    await Promise.all([loadOptions(), loadReservations()])
  } catch (error) {
    errorMessage.value = error.message || '审核工作台初始化失败'
  }
})
</script>

<template>
  <section class="review-page">
    <div class="page-heading">
      <div>
        <p>RESERVATION REVIEW</p>
        <h1>预约审核</h1>
        <span>查看用户申请，对待审核预约作出批准或拒绝决定。</span>
      </div>
    </div>

    <el-card shadow="never" class="filter-card">
      <div class="filters">
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索账号、姓名、学号或场地"
          @keyup.enter="search"
        />
        <el-select v-model="status" placeholder="预约状态">
          <el-option label="待审核" value="PENDING" />
          <el-option label="已通过" value="APPROVED" />
          <el-option label="已拒绝" value="REJECTED" />
          <el-option label="已取消" value="CANCELLED" />
          <el-option label="已完成" value="COMPLETED" />
          <el-option label="全部状态" value="ALL" />
        </el-select>
        <el-select v-model="categoryId" clearable placeholder="全部分类">
          <el-option
            v-for="category in categories"
            :key="category.id"
            :label="category.name"
            :value="category.id"
          />
        </el-select>
        <el-select v-model="venueId" clearable filterable placeholder="全部场地">
          <el-option
            v-for="venue in venues"
            :key="venue.id"
            :label="venue.name"
            :value="venue.id"
          />
        </el-select>
        <div class="date-pair">
          <el-input v-model="dateFrom" placeholder="开始日期" type="date" />
          <span>至</span>
          <el-input v-model="dateTo" placeholder="结束日期" type="date" />
        </div>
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
      <el-table
        v-loading="loading"
        :data="items"
        empty-text="当前没有符合条件的预约"
      >
        <el-table-column prop="id" label="编号" width="75" />
        <el-table-column label="申请人" min-width="150">
          <template #default="{ row }">
            <strong>{{ row.applicant.real_name || row.applicant.username }}</strong>
            <div class="sub-line">{{ row.applicant.username }}</div>
          </template>
        </el-table-column>
        <el-table-column label="场地" min-width="170">
          <template #default="{ row }">
            <strong>{{ row.venue.name }}</strong>
            <div class="sub-line">{{ row.venue.location }}</div>
          </template>
        </el-table-column>
        <el-table-column label="使用日期" min-width="115">
          <template #default="{ row }">
            {{ row.start_at.slice(0, 10) }}
          </template>
        </el-table-column>
        <el-table-column label="时段" width="115">
          <template #default="{ row }">
            {{ shortTime(row.start_at.slice(11)) }}—{{ shortTime(row.end_at.slice(11)) }}
          </template>
        </el-table-column>
        <el-table-column prop="people_count" label="人数" width="75" />
        <el-table-column prop="purpose" label="使用目的" min-width="180" />
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="reservationStatusTypes[row.status]">
              {{ reservationStatusLabels[row.status] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="提交时间" min-width="165">
          <template #default="{ row }">
            {{ formatCampusDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="210" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="showDetail(row)">查看</el-button>
            <template v-if="row.status === 'PENDING'">
              <el-button link type="success" @click="openAction(row, 'approve')">
                批准
              </el-button>
              <el-button link type="danger" @click="openAction(row, 'reject')">
                拒绝
              </el-button>
            </template>
            <el-button
              v-if="canComplete(row)"
              link
              type="warning"
              @click="confirmComplete(row)"
            >
              完成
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
          @current-change="loadReservations"
        />
      </div>
    </el-card>

    <el-dialog
      v-model="detailVisible"
      title="预约审核详情"
      width="min(760px, 94vw)"
    >
      <el-skeleton v-if="detailLoading" :rows="6" animated />
      <el-descriptions v-else-if="detail" :column="2" border>
        <el-descriptions-item label="预约编号">#{{ detail.id }}</el-descriptions-item>
        <el-descriptions-item label="当前状态">
          <el-tag :type="reservationStatusTypes[detail.status]">
            {{ reservationStatusLabels[detail.status] }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="申请人">
          {{ detail.applicant.real_name || detail.applicant.username }}
          （{{ detail.applicant.username }}）
        </el-descriptions-item>
        <el-descriptions-item label="学号">
          {{ detail.applicant.student_no || '未填写' }}
        </el-descriptions-item>
        <el-descriptions-item label="预约场地" :span="2">
          {{ detail.venue.name }} · {{ detail.venue.location }}
        </el-descriptions-item>
        <el-descriptions-item label="场地分类">
          {{ detail.venue.category.name }}
        </el-descriptions-item>
        <el-descriptions-item label="场地容量">
          {{ detail.venue.capacity }} 人
        </el-descriptions-item>
        <el-descriptions-item label="开始时间">
          {{ formatCampusDateTime(detail.start_at) }}
        </el-descriptions-item>
        <el-descriptions-item label="结束时间">
          {{ formatCampusDateTime(detail.end_at) }}
        </el-descriptions-item>
        <el-descriptions-item label="使用人数">
          {{ detail.people_count }} 人
        </el-descriptions-item>
        <el-descriptions-item label="提交时间">
          {{ formatCampusDateTime(detail.created_at) }}
        </el-descriptions-item>
        <el-descriptions-item label="场地设施" :span="2">
          <div class="facility-tags">
            <el-tag
              v-for="facility in detail.venue.facilities"
              :key="facility.id"
              effect="plain"
            >
              {{ facility.name }}
            </el-tag>
            <span v-if="!detail.venue.facilities.length">暂无设施</span>
          </div>
        </el-descriptions-item>
        <el-descriptions-item label="使用目的" :span="2">
          {{ detail.purpose }}
        </el-descriptions-item>
        <el-descriptions-item v-if="detail.reviewer" label="审核人">
          {{ detail.reviewer.real_name || detail.reviewer.username }}
        </el-descriptions-item>
        <el-descriptions-item v-if="detail.reviewed_at" label="审核时间">
          {{ formatCampusDateTime(detail.reviewed_at) }}
        </el-descriptions-item>
        <el-descriptions-item v-if="detail.review_comment" label="审核意见" :span="2">
          {{ detail.review_comment }}
        </el-descriptions-item>
        <el-descriptions-item v-if="detail.cancel_reason" label="取消原因" :span="2">
          {{ detail.cancel_reason }}
        </el-descriptions-item>
      </el-descriptions>
      <template #footer>
        <template v-if="detail?.status === 'PENDING'">
          <el-button type="danger" plain @click="openAction(detail, 'reject')">
            拒绝
          </el-button>
          <el-button type="success" @click="openAction(detail, 'approve')">
            批准
          </el-button>
        </template>
        <el-button
          v-if="detail && canComplete(detail)"
          type="warning"
          @click="confirmComplete(detail)"
        >
          标记为已完成
        </el-button>
        <el-button @click="detailVisible = false">关闭</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="actionVisible"
      :title="actionMode === 'approve' ? '批准预约' : '拒绝预约'"
      width="min(520px, 92vw)"
      append-to-body
    >
      <p class="action-summary">
        {{ actionTarget?.applicant?.real_name || actionTarget?.applicant?.username }}
        · {{ actionTarget?.venue?.name }} ·
        {{ reservationStatusLabels[actionTarget?.status] }}
      </p>
      <el-alert
        v-if="actionError"
        class="action-alert"
        :title="actionError"
        type="error"
        :closable="false"
        show-icon
      />
      <el-input
        v-model="actionComment"
        maxlength="500"
        :placeholder="actionMode === 'approve' ? '审核意见（选填）' : '请填写拒绝原因'"
        show-word-limit
        type="textarea"
        :rows="4"
      />
      <template #footer>
        <el-button @click="actionVisible = false">取消</el-button>
        <el-button
          :type="actionMode === 'approve' ? 'success' : 'danger'"
          :loading="submitting"
          @click="submitAction"
        >
          {{ actionMode === 'approve' ? '确认批准' : '确认拒绝' }}
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.review-page {
  display: grid;
  gap: 18px;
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
  font-size: 38px;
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
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.filters > * {
  min-width: 0;
}

.filters > .el-input:first-child {
  min-width: 220px;
  flex: 1 1 260px;
}

.filters > .el-select {
  width: 145px;
  flex: 0 1 145px;
}

.date-pair {
  display: grid;
  align-items: center;
  min-width: 280px;
  flex: 1 1 320px;
  grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
  gap: 6px;
}

.date-pair .el-input {
  min-width: 0;
}

.date-pair span {
  color: #8492a6;
}

.sub-line {
  margin-top: 4px;
  color: #7b8aa0;
  font-size: 13px;
}

.pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 18px;
}

.facility-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.action-summary {
  margin: 0 0 16px;
  color: #52627a;
}

.action-alert {
  margin-bottom: 14px;
}

@media (max-width: 1050px) {
  .filters > .el-select {
    flex: 1 1 150px;
  }
}

@media (max-width: 620px) {
  .filters > *,
  .date-pair {
    width: 100%;
    min-width: 100%;
  }
}
</style>

