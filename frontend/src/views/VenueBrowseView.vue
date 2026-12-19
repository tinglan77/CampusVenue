<script setup>
import { ElMessage } from 'element-plus'
import { onMounted, ref } from 'vue'

import VenueDetailDialog from '../components/VenueDetailDialog.vue'
import {
  getPublicCategories,
  getPublicFacilities,
  getPublicVenue,
  getPublicVenues,
  getVenueReviews,
} from '../api'
import {
  shortTime,
  venueStatusLabels,
  venueStatusTypes,
} from '../utils/venue-labels'

const loading = ref(false)
const errorMessage = ref('')
const venues = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(9)
const keyword = ref('')
const categoryId = ref(null)
const facilityId = ref(null)
const sortBy = ref('created_at_desc')
const categories = ref([])
const facilities = ref([])
const detailVisible = ref(false)
const detailVenue = ref(null)
const detailReviews = ref([])
const detailReviewSummary = ref({ average_rating: null, review_count: 0 })

async function loadOptions() {
  const [categoryItems, facilityItems] = await Promise.all([
    getPublicCategories(),
    getPublicFacilities(),
  ])
  categories.value = categoryItems
  facilities.value = facilityItems
}

async function loadVenues() {
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await getPublicVenues({
      page: page.value,
      page_size: pageSize.value,
      keyword: keyword.value,
      category_id: categoryId.value,
      facility_id: facilityId.value,
      sort_by: sortBy.value,
    })
    venues.value = result.items
    total.value = result.total
  } catch (error) {
    errorMessage.value = error.message || '场地资源加载失败'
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
  categoryId.value = null
  facilityId.value = null
  sortBy.value = 'created_at_desc'
  search()
}

async function showDetail(venueId) {
  try {
    detailVenue.value = await getPublicVenue(venueId)
    const reviewData = await getVenueReviews(venueId, { page: 1, page_size: 5 })
    detailReviews.value = reviewData.items.items
    detailReviewSummary.value = {
      average_rating: reviewData.average_rating,
      review_count: reviewData.review_count,
    }
    detailVisible.value = true
  } catch (error) {
    ElMessage.error(error.message || '场地已不可用')
    await loadVenues()
  }
}

onMounted(async () => {
  try {
    await Promise.all([loadOptions(), loadVenues()])
  } catch (error) {
    errorMessage.value = error.message || '初始化场地资源页失败'
  }
})
</script>

<template>
  <section class="browse-page">
    <div class="browse-heading">
      <div>
        <p>CAMPUS SPACES</p>
        <h1>发现校园场地</h1>
        <span>浏览当前开放的教室、会议室与体育活动空间。</span>
      </div>
      <div class="result-count">共 {{ total }} 个开放场地</div>
    </div>

    <el-card shadow="never" class="filter-card">
      <div class="filters">
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索场地名称或位置"
          @keyup.enter="search"
        />
        <el-select v-model="categoryId" clearable placeholder="全部分类">
          <el-option
            v-for="category in categories"
            :key="category.id"
            :label="category.name"
            :value="category.id"
          />
        </el-select>
        <el-select v-model="facilityId" clearable placeholder="全部设施">
          <el-option
            v-for="facility in facilities"
            :key="facility.id"
            :label="facility.name"
            :value="facility.id"
          />
        </el-select>
        <el-select v-model="sortBy" placeholder="排序方式">
          <el-option label="最新发布" value="created_at_desc" />
          <el-option label="容量从高到低" value="capacity_desc" />
          <el-option label="容量从低到高" value="capacity_asc" />
          <el-option label="名称排序" value="name_asc" />
        </el-select>
        <el-button type="primary" @click="search">搜索</el-button>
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
    <el-skeleton v-else-if="loading" :rows="7" animated />
    <el-empty v-else-if="!venues.length" description="没有找到符合条件的开放场地">
      <el-button @click="resetFilters">清除筛选</el-button>
    </el-empty>
    <div v-else class="venue-grid">
      <article v-for="venue in venues" :key="venue.id" class="venue-card">
        <div class="venue-cover">
          <span>{{ venue.category.name }}</span>
          <el-tag :type="venueStatusTypes[venue.status]" effect="dark">
            {{ venueStatusLabels[venue.status] }}
          </el-tag>
        </div>
        <div class="venue-body">
          <h2>{{ venue.name }}</h2>
          <p class="location">{{ venue.location }}</p>
          <p class="description">{{ venue.description || '暂无场地描述' }}</p>
          <dl>
            <div>
              <dt>容纳人数</dt>
              <dd>{{ venue.capacity }} 人</dd>
            </div>
            <div>
              <dt>开放时段</dt>
              <dd>{{ shortTime(venue.open_time) }}—{{ shortTime(venue.close_time) }}</dd>
            </div>
          </dl>
          <div class="tags">
            <el-tag
              v-for="facility in venue.facilities"
              :key="facility.id"
              effect="plain"
              type="info"
            >
              {{ facility.name }}
            </el-tag>
            <span v-if="!venue.facilities.length" class="no-facility">暂无设施信息</span>
          </div>
          <div class="rating-line">
            <template v-if="venue.review_count">
              <span class="star">★</span>
              <strong>{{ venue.average_rating.toFixed(1) }}</strong>
              <span>（{{ venue.review_count }} 条评价）</span>
            </template>
            <span v-else>暂无评价</span>
          </div>
          <div class="card-actions">
            <el-button @click="showDetail(venue.id)">查看场地详情</el-button>
            <el-button
              type="primary"
              @click="$router.push({ name: 'reservationCreate', params: { venueId: venue.id } })"
            >
              立即预约
            </el-button>
          </div>
        </div>
      </article>
    </div>

    <div v-if="total > pageSize" class="pagination">
      <el-pagination
        v-model:current-page="page"
        :page-size="pageSize"
        :total="total"
        layout="prev, pager, next"
        @current-change="loadVenues"
      />
    </div>

    <VenueDetailDialog
      v-model="detailVisible"
      :venue="detailVenue"
      :reviews="detailReviews"
      :review-summary="detailReviewSummary"
    />
  </section>
</template>

<style scoped>
.browse-page {
  display: grid;
  gap: 20px;
}

.browse-heading {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
}

.browse-heading p {
  margin: 0 0 8px;
  color: #0d9488;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.13em;
}

.browse-heading h1 {
  margin: 0 0 8px;
  color: #16315c;
  font-size: clamp(32px, 5vw, 48px);
}

.browse-heading span,
.result-count {
  color: #64748b;
}

.filter-card {
  border: 1px solid #e4ebf4;
  border-radius: 18px;
}

.filters {
  display: grid;
  grid-template-columns: minmax(210px, 1.3fr) 150px 150px 170px auto auto;
  gap: 10px;
}

.venue-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 18px;
}

.venue-card {
  overflow: hidden;
  background: #fff;
  border: 1px solid #e4ebf4;
  border-radius: 20px;
  box-shadow: 0 12px 34px rgb(30 64 175 / 7%);
}

.venue-cover {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 86px;
  padding: 20px;
  color: #e0f2fe;
  font-weight: 700;
  background:
    radial-gradient(circle at 85% 15%, rgb(125 211 252 / 28%), transparent 28%),
    linear-gradient(135deg, #12335f, #0f766e);
}

.venue-body {
  padding: 22px;
}

.venue-body h2 {
  margin: 0 0 8px;
  color: #16315c;
  font-size: 21px;
}

.location {
  margin: 0 0 12px;
  color: #0f766e;
  font-weight: 600;
}

.description {
  min-height: 48px;
  margin: 0 0 18px;
  color: #64748b;
  line-height: 1.7;
}

dl {
  display: grid;
  margin: 0 0 16px;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

dl div {
  padding: 10px;
  background: #f5f8fc;
  border-radius: 10px;
}

dt {
  margin-bottom: 4px;
  color: #8492a6;
  font-size: 12px;
}

dd {
  margin: 0;
  color: #274266;
  font-weight: 700;
}

.tags {
  display: flex;
  min-height: 28px;
  flex-wrap: wrap;
  gap: 6px;
}

.rating-line {
  display: flex;
  align-items: center;
  margin-top: 14px;
  color: #718096;
  font-size: 13px;
  gap: 4px;
}

.rating-line .star {
  color: #f59e0b;
  font-size: 17px;
}

.no-facility {
  color: #94a3b8;
  font-size: 13px;
}

.card-actions {
  display: grid;
  margin-top: 18px;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.card-actions .el-button {
  width: 100%;
  margin: 0;
}

.pagination {
  display: flex;
  justify-content: center;
}

@media (max-width: 960px) {
  .venue-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .filters {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 620px) {
  .venue-grid,
  .filters {
    grid-template-columns: 1fr;
  }

  .browse-heading {
    align-items: flex-start;
    flex-direction: column;
    gap: 8px;
  }
}
</style>

