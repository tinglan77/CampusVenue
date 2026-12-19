<script setup>
import { ElMessage } from 'element-plus'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  createReservation,
  getPublicVenue,
  getVenueAvailability,
} from '../api'
import {
  campusToday,
  clockFromIso,
  formatCampusDateTime,
  toCampusIso,
} from '../utils/campus-time'

const route = useRoute()
const router = useRouter()
const today = campusToday()
const venueId = Number(route.params.venueId)
const venue = ref(null)
const loading = ref(true)
const pageError = ref('')
const availability = ref(null)
const availabilityLoading = ref(false)
const availabilityError = ref('')
const submitting = ref(false)
const submitError = ref('')
const conflictMessage = ref('')
const successReservation = ref(null)
const formRef = ref()

const form = reactive({
  date: today,
  start_time: '',
  end_time: '',
  people_count: 1,
  purpose: '',
})

function validateDate(rule, value, callback) {
  if (!value) callback(new Error('请选择预约日期'))
  else if (value < today) callback(new Error('不能选择过去的日期'))
  else callback()
}

function validateClock(rule, value, callback) {
  if (!value) callback(new Error('请选择时间'))
  else if (!venue.value) callback()
  else {
    const clock = value.length === 5 ? `${value}:00` : value
    if (clock < venue.value.open_time || clock > venue.value.close_time) {
      callback(new Error('时间必须位于场地开放时段内'))
    } else callback()
  }
}

function validateEndTime(rule, value, callback) {
  validateClock(rule, value, () => {
    if (value && form.start_time && value <= form.start_time) {
      callback(new Error('结束时间必须晚于开始时间'))
    } else callback()
  })
}

const rules = {
  date: [{ validator: validateDate, trigger: 'change' }],
  start_time: [{ validator: validateClock, trigger: ['blur', 'change'] }],
  end_time: [{ validator: validateEndTime, trigger: ['blur', 'change'] }],
  people_count: [{ required: true, message: '请输入使用人数', trigger: 'change' }],
  purpose: [{ required: true, message: '请输入使用目的', trigger: 'blur' }],
}

const selectedConflict = computed(() => {
  if (
    !availability.value ||
    !form.date ||
    !form.start_time ||
    !form.end_time ||
    form.start_time >= form.end_time
  ) {
    return false
  }
  const selectedStart = new Date(toCampusIso(form.date, form.start_time)).getTime()
  const selectedEnd = new Date(toCampusIso(form.date, form.end_time)).getTime()
  return availability.value.occupied.some((interval) => {
    const occupiedStart = new Date(interval.start_at).getTime()
    const occupiedEnd = new Date(interval.end_at).getTime()
    return occupiedStart < selectedEnd && occupiedEnd > selectedStart
  })
})

async function loadAvailability() {
  if (!form.date || form.date < today || !venue.value) return
  availabilityLoading.value = true
  availabilityError.value = ''
  try {
    availability.value = await getVenueAvailability(venueId, form.date)
  } catch (error) {
    availability.value = null
    availabilityError.value = error.message || '可用时段加载失败'
  } finally {
    availabilityLoading.value = false
  }
}

watch(() => form.date, loadAvailability)

async function submit() {
  submitError.value = ''
  conflictMessage.value = ''
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return
  if (!availability.value) {
    await loadAvailability()
  }
  if (selectedConflict.value) {
    conflictMessage.value = '所选时间与已知占用时段冲突，请重新选择'
    return
  }

  submitting.value = true
  try {
    successReservation.value = await createReservation(venueId, {
      start_at: toCampusIso(form.date, form.start_time),
      end_at: toCampusIso(form.date, form.end_time),
      people_count: form.people_count,
      purpose: form.purpose.trim(),
    })
    ElMessage.success('预约已提交，当前状态为待审核')
  } catch (error) {
    if (error.status === 409) {
      conflictMessage.value = '该场地在所选时段已被预约，请重新选择'
      await loadAvailability()
    } else {
      submitError.value = error.message || '预约提交失败'
    }
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  loading.value = true
  try {
    venue.value = await getPublicVenue(venueId)
    await loadAvailability()
  } catch (error) {
    pageError.value = error.message || '场地暂不可预约'
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <section class="booking-page">
    <div class="page-heading">
      <div>
        <p>VENUE RESERVATION</p>
        <h1>提交场地预约</h1>
        <span>选择空闲日期与时段，提交后由管理员审核。</span>
      </div>
      <el-button @click="router.push('/venues')">返回场地资源</el-button>
    </div>

    <el-skeleton v-if="loading" :rows="8" animated />
    <el-alert
      v-else-if="pageError"
      :title="pageError"
      type="error"
      :closable="false"
      show-icon
    />
    <el-result
      v-else-if="successReservation"
      icon="success"
      title="预约提交成功"
      :sub-title="`${successReservation.venue.name} · ${formatCampusDateTime(successReservation.start_at)}—${clockFromIso(successReservation.end_at)}`"
    >
      <template #extra>
        <el-tag type="warning" size="large">待审核</el-tag>
        <div class="success-actions">
          <el-button @click="router.push('/venues')">继续浏览</el-button>
          <el-button type="primary" @click="router.push('/my-reservations')">
            查看我的预约
          </el-button>
        </div>
      </template>
    </el-result>

    <div v-else-if="venue" class="booking-grid">
      <el-card shadow="never" class="venue-summary">
        <p class="eyebrow">当前场地</p>
        <h2>{{ venue.name }}</h2>
        <el-tag type="success">{{ venue.category.name }}</el-tag>
        <dl>
          <div>
            <dt>所在位置</dt>
            <dd>{{ venue.location }}</dd>
          </div>
          <div>
            <dt>容纳人数</dt>
            <dd>{{ venue.capacity }} 人</dd>
          </div>
          <div>
            <dt>每日开放时间</dt>
            <dd>{{ clockFromIso(`0000-00-00T${venue.open_time}`) }}—{{ clockFromIso(`0000-00-00T${venue.close_time}`) }}</dd>
          </div>
          <div>
            <dt>场地设施</dt>
            <dd>
              {{ venue.facilities.map((item) => item.name).join('、') || '暂无设施' }}
            </dd>
          </div>
        </dl>
      </el-card>

      <el-card shadow="never" class="booking-form-card">
        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          @submit.prevent="submit"
        >
          <div class="form-grid">
            <el-form-item label="预约日期" prop="date">
              <el-input v-model="form.date" :min="today" type="date" />
            </el-form-item>
            <el-form-item label="使用人数" prop="people_count">
              <el-input-number
                v-model="form.people_count"
                :min="1"
                :max="venue.capacity"
                style="width: 100%"
              />
            </el-form-item>
            <el-form-item label="开始时间" prop="start_time">
              <el-input
                v-model="form.start_time"
                :min="venue.open_time"
                :max="venue.close_time"
                step="60"
                type="time"
              />
            </el-form-item>
            <el-form-item label="结束时间" prop="end_time">
              <el-input
                v-model="form.end_time"
                :min="venue.open_time"
                :max="venue.close_time"
                step="60"
                type="time"
              />
            </el-form-item>
          </div>
          <el-form-item label="使用目的" prop="purpose">
            <el-input
              v-model="form.purpose"
              maxlength="500"
              placeholder="请说明课程、会议或活动用途"
              show-word-limit
              type="textarea"
              :rows="3"
            />
          </el-form-item>
          <el-button
            class="submit-button"
            type="primary"
            native-type="submit"
            :loading="submitting"
          >
            提交预约
          </el-button>
        </el-form>
      </el-card>

      <el-card shadow="never" class="availability-card">
        <template #header>
          <div class="card-header">
            <strong>{{ form.date }} 可用情况</strong>
            <el-button link type="primary" @click="loadAvailability">
              刷新时段
            </el-button>
          </div>
        </template>
        <el-alert
          v-if="availabilityError"
          :title="availabilityError"
          type="error"
          :closable="false"
        />
        <el-skeleton v-else-if="availabilityLoading" :rows="3" animated />
        <template v-else-if="availability">
          <h3>已占用</h3>
          <div class="interval-list">
            <el-tag
              v-for="interval in availability.occupied"
              :key="`${interval.start_at}-${interval.end_at}`"
              type="danger"
              effect="plain"
            >
              {{ clockFromIso(interval.start_at) }}—{{ clockFromIso(interval.end_at) }}
            </el-tag>
            <span v-if="!availability.occupied.length" class="muted">当天暂无占用</span>
          </div>
          <h3>可预约时段</h3>
          <div class="interval-list">
            <el-tag
              v-for="interval in availability.available"
              :key="`${interval.start_at}-${interval.end_at}`"
              type="success"
              effect="plain"
            >
              {{ clockFromIso(interval.start_at) }}—{{ clockFromIso(interval.end_at) }}
            </el-tag>
            <span v-if="!availability.available.length" class="muted">当天已无可预约时段</span>
          </div>
          <el-alert
            v-if="selectedConflict"
            class="conflict-alert"
            title="当前选择与已占用时段冲突，请重新选择"
            type="warning"
            :closable="false"
            show-icon
          />
        </template>
      </el-card>

      <el-alert
        v-if="conflictMessage"
        class="booking-alert"
        :title="conflictMessage"
        type="error"
        :closable="false"
        show-icon
      />
      <el-alert
        v-if="submitError"
        class="booking-alert"
        :title="submitError"
        type="error"
        :closable="false"
        show-icon
      />
    </div>
  </section>
</template>

<style scoped>
.booking-page {
  display: grid;
  gap: 20px;
}

.page-heading {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
}

.page-heading p,
.eyebrow {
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

.booking-grid {
  display: grid;
  grid-template-columns: 0.8fr 1.2fr;
  gap: 18px;
}

.booking-grid :deep(.el-card) {
  border: 1px solid #e4ebf4;
  border-radius: 18px;
}

.booking-form-card,
.availability-card,
.booking-alert {
  grid-column: 1 / -1;
}

.venue-summary h2 {
  margin: 0 0 12px;
  color: #16315c;
}

.venue-summary dl {
  display: grid;
  margin: 20px 0 0;
  gap: 14px;
}

.venue-summary dt {
  margin-bottom: 4px;
  color: #8492a6;
  font-size: 12px;
}

.venue-summary dd {
  margin: 0;
  color: #274266;
  line-height: 1.6;
}

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 18px;
}

.submit-button {
  width: 100%;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.availability-card h3 {
  margin: 8px 0 10px;
  color: #334e70;
  font-size: 14px;
}

.interval-list {
  display: flex;
  min-height: 30px;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 18px;
}

.muted {
  color: #94a3b8;
}

.conflict-alert {
  margin-top: 8px;
}

.success-actions {
  display: flex;
  justify-content: center;
  gap: 10px;
  margin-top: 20px;
}

@media (max-width: 760px) {
  .booking-grid,
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>

