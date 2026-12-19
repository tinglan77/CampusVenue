<script setup>
import { shortTime, venueStatusLabels, venueStatusTypes } from '../utils/venue-labels'

defineProps({
  modelValue: {
    type: Boolean,
    required: true,
  },
  venue: {
    type: Object,
    default: null,
  },
  reviews: {
    type: Array,
    default: () => [],
  },
  reviewSummary: {
    type: Object,
    default: () => ({ average_rating: null, review_count: 0 }),
  },
})

defineEmits(['update:modelValue'])
</script>

<template>
  <el-dialog
    :model-value="modelValue"
    :title="venue?.name || '场地详情'"
    width="min(720px, 92vw)"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <el-descriptions v-if="venue" :column="2" border>
      <el-descriptions-item label="所属分类">
        {{ venue.category.name }}
      </el-descriptions-item>
      <el-descriptions-item label="场地状态">
        <el-tag :type="venueStatusTypes[venue.status]">
          {{ venueStatusLabels[venue.status] }}
        </el-tag>
      </el-descriptions-item>
      <el-descriptions-item label="所在位置">
        {{ venue.location }}
      </el-descriptions-item>
      <el-descriptions-item label="容纳人数">
        {{ venue.capacity }} 人
      </el-descriptions-item>
      <el-descriptions-item label="开放时间">
        {{ shortTime(venue.open_time) }}—{{ shortTime(venue.close_time) }}
      </el-descriptions-item>
      <el-descriptions-item label="场地编号">
        #{{ venue.id }}
      </el-descriptions-item>
      <el-descriptions-item label="设施" :span="2">
        <div v-if="venue.facilities.length" class="facility-tags">
          <el-tag
            v-for="facility in venue.facilities"
            :key="facility.id"
            effect="plain"
          >
            {{ facility.name }}
          </el-tag>
        </div>
        <span v-else class="muted">暂未配置设施</span>
      </el-descriptions-item>
      <el-descriptions-item label="场地描述" :span="2">
        {{ venue.description || '暂无描述' }}
      </el-descriptions-item>
    </el-descriptions>
    <section v-if="venue" class="review-section">
      <div class="review-heading">
        <h3>场地评价</h3>
        <div v-if="reviewSummary.review_count" class="review-score">
          <span>★</span>
          <strong>{{ reviewSummary.average_rating.toFixed(1) }}</strong>
          <small>{{ reviewSummary.review_count }} 条评价</small>
        </div>
      </div>
      <p v-if="!reviews.length" class="muted">暂无评价</p>
      <article v-for="review in reviews" :key="review.id">
        <div>
          <strong>校园用户</strong>
          <el-rate :model-value="review.rating" disabled size="small" />
        </div>
        <p>{{ review.content || '该用户未填写文字评价' }}</p>
        <time>{{ review.created_at.slice(0, 10) }}</time>
      </article>
    </section>
  </el-dialog>
</template>

<style scoped>
.facility-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.muted {
  color: #94a3b8;
}

.review-section {
  margin-top: 24px;
}

.review-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.review-heading h3 {
  margin: 0;
  color: #16315c;
}

.review-score {
  display: flex;
  align-items: center;
  color: #64748b;
  gap: 5px;
}

.review-score span {
  color: #f59e0b;
  font-size: 18px;
}

.review-score strong {
  color: #16315c;
  font-size: 20px;
}

.review-section article {
  padding: 14px 0;
  border-top: 1px solid #edf2f7;
}

.review-section article > div {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.review-section article p {
  margin: 8px 0 4px;
  color: #475569;
  line-height: 1.7;
  white-space: pre-wrap;
}

.review-section article time {
  color: #94a3b8;
  font-size: 12px;
}
</style>

