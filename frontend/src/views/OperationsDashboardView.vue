<script setup>
import { onMounted, ref } from 'vue'

import {
  getAdminReservations,
  getAdminStatsOverview,
  getAdminStatsReservations,
  getAdminStatsVenues,
} from '../api'
import { formatCampusDateTime } from '../utils/campus-time'
import { reservationStatusLabels } from '../utils/venue-labels'

const loading = ref(true)
const errorMessage = ref('')
const overview = ref(null)
const trend = ref([])
const venues = ref(null)
const pending = ref([])

const cards = ref([])
const maxTrend = ref(1)

async function loadDashboard() {
  loading.value = true
  errorMessage.value = ''
  try {
    const [overviewData, trendData, venueData, pendingData] = await Promise.all([
      getAdminStatsOverview(),
      getAdminStatsReservations(12),
      getAdminStatsVenues(),
      getAdminReservations({ status: 'PENDING', page: 1, page_size: 5 }),
    ])
    overview.value = overviewData
    trend.value = trendData.trend
    maxTrend.value = Math.max(
      1,
      ...trendData.trend.flatMap((point) => [
        point.submitted,
        point.approved,
        point.rejected,
      ]),
    )
    venues.value = venueData
    pending.value = pendingData.items
    cards.value = [
      { label: '用户总数', value: overviewData.users.total, note: `启用 ${overviewData.users.active}` },
      { label: '场地总数', value: overviewData.venues.total, note: `开放 ${overviewData.venues.open}` },
      { label: '预约总数', value: overviewData.reservations.total, note: '全部状态' },
      { label: '待审核', value: overviewData.reservations.pending, note: '等待处理', accent: 'warning' },
      { label: '已通过', value: overviewData.reservations.approved, note: '继续占用时段', accent: 'success' },
      { label: '已完成', value: overviewData.reservations.completed, note: '可进行评价' },
      { label: '已拒绝', value: overviewData.reservations.rejected, note: '不占用时段', accent: 'danger' },
      { label: '已取消', value: overviewData.reservations.cancelled, note: '不占用时段' },
    ]
  } catch (error) {
    errorMessage.value = error.message || '运营数据加载失败'
  } finally {
    loading.value = false
  }
}

onMounted(loadDashboard)
</script>

<template>
  <section class="dashboard-page">
    <div class="page-heading">
      <div>
        <p>OPERATIONS OVERVIEW</p>
        <h1>运营仪表盘</h1>
        <span>所有数字均来自 MySQL 实时聚合，刷新后反映最新业务状态。</span>
      </div>
      <el-button :loading="loading" @click="loadDashboard">刷新数据</el-button>
    </div>

    <el-alert v-if="errorMessage" :title="errorMessage" type="error" :closable="false" />
    <el-skeleton v-else-if="loading" :rows="10" animated />
    <template v-else-if="overview">
      <div class="stat-grid">
        <article v-for="card in cards" :key="card.label" :class="card.accent">
          <span>{{ card.label }}</span>
          <strong>{{ card.value }}</strong>
          <small>{{ card.note }}</small>
        </article>
      </div>

      <div class="dashboard-grid">
        <el-card shadow="never" class="trend-card">
          <template #header>
            <div class="card-title">
              <strong>近 12 个月预约趋势</strong>
              <div class="legend">
                <span class="submitted">提交</span>
                <span class="approved">批准</span>
                <span class="rejected">拒绝</span>
              </div>
            </div>
          </template>
          <div class="trend-chart" aria-label="预约趋势图">
            <div v-for="point in trend" :key="point.month" class="trend-column">
              <div class="bars">
                <i class="submitted" :style="{ height: `${Math.max(3, point.submitted / maxTrend * 130)}px` }" :title="`提交 ${point.submitted}`"></i>
                <i class="approved" :style="{ height: `${Math.max(3, point.approved / maxTrend * 130)}px` }" :title="`批准 ${point.approved}`"></i>
                <i class="rejected" :style="{ height: `${Math.max(3, point.rejected / maxTrend * 130)}px` }" :title="`拒绝 ${point.rejected}`"></i>
              </div>
              <span>{{ point.month.slice(5) }}月</span>
            </div>
          </div>
        </el-card>

        <el-card shadow="never" class="pending-card">
          <template #header>
            <div class="card-title">
              <strong>最近待审核</strong>
              <el-button link type="primary" @click="$router.push('/admin/reservations')">进入审核台</el-button>
            </div>
          </template>
          <el-empty v-if="!pending.length" description="暂无待审核预约" :image-size="70" />
          <div v-else class="pending-list">
            <div v-for="item in pending" :key="item.id">
              <strong>{{ item.applicant.real_name || item.applicant.username }}</strong>
              <span>{{ item.venue.name }}</span>
              <small>{{ formatCampusDateTime(item.start_at) }} · {{ item.people_count }} 人</small>
            </div>
          </div>
        </el-card>

        <el-card shadow="never" class="popular-card">
          <template #header><strong>热门场地排行</strong></template>
          <p class="definition">{{ venues.usage_definition }}</p>
          <el-empty v-if="!venues.popular_venues.length" description="暂无有效使用数据" :image-size="70" />
          <ol v-else>
            <li v-for="(item, index) in venues.popular_venues" :key="item.venue_id">
              <span class="rank">{{ index + 1 }}</span>
              <div>
                <strong>{{ item.venue_name }}</strong>
                <small>{{ item.category_name }} · 已完成 {{ item.completed_count }}</small>
              </div>
              <b>{{ item.reservation_count }} 次</b>
            </li>
          </ol>
        </el-card>

        <el-card shadow="never" class="category-card">
          <template #header><strong>分类使用统计</strong></template>
          <el-table :data="venues.categories" size="small">
            <el-table-column prop="category_name" label="分类" />
            <el-table-column prop="venue_count" label="场地数" width="85" />
            <el-table-column prop="reservation_count" label="有效预约" width="95" />
          </el-table>
        </el-card>
      </div>
    </template>
  </section>
</template>

<style scoped>
.dashboard-page { display: grid; gap: 20px; }
.page-heading { display: flex; align-items: flex-end; justify-content: space-between; }
.page-heading p { margin: 0 0 8px; color: #0d9488; font-size: 12px; font-weight: 800; letter-spacing: 0.13em; }
.page-heading h1 { margin: 0 0 8px; color: #16315c; font-size: 40px; }
.page-heading span { color: #64748b; }
.stat-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
.stat-grid article { display: grid; padding: 20px; background: #fff; border: 1px solid #e4ebf4; border-left: 4px solid #3b82f6; border-radius: 16px; gap: 7px; }
.stat-grid article.warning { border-left-color: #f59e0b; }
.stat-grid article.success { border-left-color: #10b981; }
.stat-grid article.danger { border-left-color: #ef4444; }
.stat-grid span, .stat-grid small { color: #718096; }
.stat-grid strong { color: #16315c; font-size: 34px; }
.dashboard-grid { display: grid; grid-template-columns: 1.45fr 0.8fr; gap: 18px; }
.dashboard-grid :deep(.el-card) { border: 1px solid #e4ebf4; border-radius: 18px; }
.card-title { display: flex; align-items: center; justify-content: space-between; }
.legend { display: flex; gap: 12px; font-size: 12px; }
.legend span::before { display: inline-block; width: 8px; height: 8px; margin-right: 4px; border-radius: 2px; content: ''; }
.submitted::before, i.submitted { background: #3b82f6; }
.approved::before, i.approved { background: #10b981; }
.rejected::before, i.rejected { background: #ef4444; }
.trend-chart { display: grid; align-items: end; min-height: 190px; grid-template-columns: repeat(12, 1fr); gap: 7px; }
.trend-column { display: grid; justify-items: center; gap: 8px; }
.bars { display: flex; align-items: end; height: 135px; gap: 3px; }
.bars i { display: block; width: 7px; border-radius: 4px 4px 0 0; }
.trend-column > span { color: #8492a6; font-size: 12px; }
.pending-list { display: grid; gap: 10px; }
.pending-list > div { display: grid; padding: 12px; background: #f5f8fc; border-radius: 10px; gap: 4px; }
.pending-list span, .pending-list small { color: #718096; }
.definition { margin: 0 0 12px; color: #718096; font-size: 13px; line-height: 1.6; }
ol { display: grid; margin: 0; padding: 0; list-style: none; gap: 12px; }
ol li { display: grid; align-items: center; grid-template-columns: 30px 1fr auto; gap: 10px; }
.rank { display: grid; width: 28px; height: 28px; color: #0f5d95; font-weight: 800; background: #e0f2fe; border-radius: 8px; place-items: center; }
ol small { display: block; margin-top: 4px; color: #718096; }
@media (max-width: 900px) { .stat-grid { grid-template-columns: repeat(2, 1fr); } .dashboard-grid { grid-template-columns: 1fr; } }
@media (max-width: 560px) { .stat-grid { grid-template-columns: 1fr; } .trend-chart { overflow-x: auto; } }
</style>

