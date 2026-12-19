<script setup>
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, ref } from 'vue'

import {
  cancelReservation as cancelReservationRequest,
  createReservationReview,
  getMyReservation,
  getMyReservations,
  updateMyReview,
} from '../api'
import {
  formatCampusDateTime,
} from '../utils/campus-time'
import {
  reservationStatusLabels,
  reservationStatusTypes,
  shortTime,
} from '../utils/venue-labels'

const loading = ref(false)
const errorMessage = ref('')
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(8)
const status = ref('')
const detailVisible = ref(false)
const detail = ref(null)
const reviewDialogVisible = ref(false)
const reviewSubmitting = ref(false)
const reviewError = ref('')
const reviewTarget = ref(null)
const editingReviewId = ref(null)
const reviewForm = ref({ rating: 5, content: '' })

async function loadReservations() {
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await getMyReservations({
      page: page.value,
      page_size: pageSize.value,
      status: status.value,
      sort_by: 'created_at_desc',
    })
    items.value = result.items
    total.value = result.total
  } catch (error) {
    errorMessage.value = error.message || '预约记录加载失败'
  } finally {
    loading.value = false
  }
}

function filterChanged() {
  page.value = 1
  loadReservations()
}

function canCancel(row) {
  return (
    ['PENDING', 'APPROVED'].includes(row.status) &&
    new Date(row.start_at).getTime() > Date.now()
  )
}

async function showDetail(row) {
  try {
    detail.value = await getMyReservation(row.id)
    detailVisible.value = true
  } catch (error) {
    ElMessage.error(error.message || '预约详情加载失败')
  }
}

async function confirmCancel(row) {
  try {
    const result = await ElMessageBox.prompt(
      '确认取消这条预约吗？可填写取消原因。',
      '取消预约',
      {
        confirmButtonText: '确认取消',
        cancelButtonText: '暂不取消',
        inputPlaceholder: '取消原因（选填，最多 500 字）',
        inputValidator: (value) =>
          !value || value.length <= 500 || '取消原因不能超过 500 字',
      },
    )
    await cancelReservationRequest(row.id, result.value?.trim() || null)
    ElMessage.success('预约已取消，该时段已重新释放')
    detailVisible.value = false
    await loadReservations()
  } catch (error) {
    if (error !== 'cancel' && error !== 'close') {
      ElMessage.error(error.message || '取消预约失败')
      await loadReservations()
    }
  }
}

function openReviewDialog(row, edit = false) {
  reviewTarget.value = row
  editingReviewId.value = edit ? row.review?.id : null
  reviewForm.value = {
    rating: edit ? row.review.rating : 5,
    content: edit ? row.review.content || '' : '',
  }
  reviewError.value = ''
  reviewDialogVisible.value = true
}

async function saveReview() {
  if (!reviewForm.value.rating || reviewForm.value.rating < 1) {
    reviewError.value = '请选择 1～5 星评分'
    return
  }
  if (reviewForm.value.content.length > 500) {
    reviewError.value = '评价内容不能超过 500 个字符'
    return
  }
  reviewSubmitting.value = true
  reviewError.value = ''
  try {
    const payload = {
      rating: reviewForm.value.rating,
      content: reviewForm.value.content.trim() || null,
    }
    if (editingReviewId.value) {
      await updateMyReview(editingReviewId.value, payload)
      ElMessage.success('评价已更新')
    } else {
      await createReservationReview(reviewTarget.value.id, payload)
      ElMessage.success('评价已提交')
    }
    reviewDialogVisible.value = false
    await loadReservations()
    if (detailVisible.value && detail.value?.id === reviewTarget.value.id) {
      detail.value = await getMyReservation(detail.value.id)
    }
  } catch (error) {
    reviewError.value = error.message || '提交评价失败'
  } finally {
    reviewSubmitting.value = false
  }
}

onMounted(loadReservations)
</script>

<template>
  <section class="reservations-page">
    <div class="page-heading">
      <div>
        <p>MY RESERVATIONS</p>
        <h1>我的预约</h1>
        <span>查看本人提交的场地预约，并在开始前取消待处理预约。</span>
      </div>
      <el-button type="primary" @click="$router.push('/venues')">预约新场地</el-button>
    </div>

    <el-card shadow="never" class="filter-card">
      <div class="filters">
        <el-select
          v-model="status"
          clearable
          placeholder="全部预约状态"
          @change="filterChanged"
        >
          <el-option label="待审核" value="PENDING" />
          <el-option label="已通过" value="APPROVED" />
          <el-option label="已拒绝" value="REJECTED" />
          <el-option label="已取消" value="CANCELLED" />
          <el-option label="已完成" value="COMPLETED" />
        </el-select>
        <el-button @click="filterChanged">刷新</el-button>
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
        empty-text="还没有预约记录"
      >
        <el-table-column label="预约场地" min-width="190">
          <template #default="{ row }">
            <strong>{{ row.venue.name }}</strong>
            <div class="sub-line">{{ row.venue.location }}</div>
          </template>
        </el-table-column>
        <el-table-column label="预约时间" min-width="210">
          <template #default="{ row }">
            <div>{{ formatCampusDateTime(row.start_at).slice(0, 10) }}</div>
            <div class="sub-line">
              {{ shortTime(row.start_at.slice(11)) }}—{{ shortTime(row.end_at.slice(11)) }}
            </div>
          </template>
        </el-table-column>
        <el-table-column label="人数" width="80">
          <template #default="{ row }">{{ row.people_count }} 人</template>
        </el-table-column>
        <el-table-column prop="purpose" label="使用目的" min-width="180" />
        <el-table-column label="状态" width="105">
          <template #default="{ row }">
            <el-tag :type="reservationStatusTypes[row.status]">
              {{ reservationStatusLabels[row.status] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="提交时间" min-width="170">
          <template #default="{ row }">
            {{ formatCampusDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="showDetail(row)">详情</el-button>
            <el-button
              v-if="canCancel(row)"
              link
              type="danger"
              @click="confirmCancel(row)"
            >
              取消预约
            </el-button>
            <el-button
              v-if="row.status === 'COMPLETED'"
              link
              type="warning"
              @click="openReviewDialog(row, Boolean(row.review))"
            >
              {{ row.review ? '修改评价' : '去评价' }}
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
      title="预约详情"
      width="min(680px, 92vw)"
    >
      <el-descriptions v-if="detail" :column="2" border>
        <el-descriptions-item label="预约编号">#{{ detail.id }}</el-descriptions-item>
        <el-descriptions-item label="当前状态">
          <el-tag :type="reservationStatusTypes[detail.status]">
            {{ reservationStatusLabels[detail.status] }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="预约场地" :span="2">
          {{ detail.venue.name }} · {{ detail.venue.location }}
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
        <el-descriptions-item label="使用目的" :span="2">
          {{ detail.purpose }}
        </el-descriptions-item>
        <el-descriptions-item v-if="detail.reviewed_at" label="审核时间">
          {{ formatCampusDateTime(detail.reviewed_at) }}
        </el-descriptions-item>
        <el-descriptions-item
          v-if="detail.review_comment"
          label="审核意见"
          :span="2"
        >
          {{ detail.review_comment }}
        </el-descriptions-item>
        <el-descriptions-item
          v-if="detail.cancel_reason"
          label="取消原因"
          :span="2"
        >
          {{ detail.cancel_reason }}
        </el-descriptions-item>
        <el-descriptions-item v-if="detail.review" label="我的评价" :span="2">
          <div class="review-result">
            <el-rate :model-value="detail.review.rating" disabled />
            <p>{{ detail.review.content || '未填写文字评价' }}</p>
          </div>
        </el-descriptions-item>
      </el-descriptions>
    </el-dialog>

    <el-dialog
      v-model="reviewDialogVisible"
      :title="editingReviewId ? '修改评价' : '评价本次场地使用'"
      width="min(520px, 92vw)"
      append-to-body
    >
      <p class="review-target">
        {{ reviewTarget?.venue?.name }} · {{ reviewTarget?.start_at?.slice(0, 10) }}
      </p>
      <el-alert v-if="reviewError" :title="reviewError" type="error" :closable="false" class="review-error" />
      <el-form label-position="top">
        <el-form-item label="综合评分">
          <el-rate v-model="reviewForm.rating" show-score score-template="{value} 星" />
        </el-form-item>
        <el-form-item label="评价内容">
          <el-input
            v-model="reviewForm.content"
            maxlength="500"
            placeholder="分享场地环境、设施或使用体验（选填）"
            show-word-limit
            type="textarea"
            :rows="5"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="reviewDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="reviewSubmitting" @click="saveReview">
          提交评价
        </el-button>
      </template>
    </el-dialog>
  </section>
</template>

<style scoped>
.reservations-page {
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
  gap: 12px;
}

.filters .el-select {
  width: 220px;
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

.review-result p {
  margin: 8px 0 0;
  line-height: 1.7;
  white-space: pre-wrap;
}

.review-target {
  margin: 0 0 14px;
  color: #52627a;
}

.review-error {
  margin-bottom: 14px;
}

@media (max-width: 680px) {
  .page-heading {
    align-items: flex-start;
    flex-direction: column;
    gap: 14px;
  }
}
</style>

