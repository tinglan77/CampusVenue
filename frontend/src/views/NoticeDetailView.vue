<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { getPublicNotice } from '../api'
import { formatCampusDateTime } from '../utils/campus-time'

const route = useRoute()
const router = useRouter()
const loading = ref(true)
const errorMessage = ref('')
const notice = ref(null)

async function loadNotice() {
  loading.value = true
  errorMessage.value = ''
  try {
    notice.value = await getPublicNotice(Number(route.params.id))
  } catch (error) {
    notice.value = null
    errorMessage.value = error.message || '公告不存在或未发布'
  } finally {
    loading.value = false
  }
}

watch(() => route.params.id, loadNotice)
onMounted(loadNotice)
</script>

<template>
  <section class="notice-detail-page">
    <el-button class="back-button" @click="router.push('/notices')">← 返回公告列表</el-button>
    <el-skeleton v-if="loading" :rows="8" animated />
    <el-result v-else-if="errorMessage" icon="warning" title="无法查看公告" :sub-title="errorMessage" />
    <article v-else-if="notice">
      <p class="published-time">{{ formatCampusDateTime(notice.published_at) }}</p>
      <h1>{{ notice.title }}</h1>
      <div class="plain-content">{{ notice.content }}</div>
    </article>
  </section>
</template>

<style scoped>
.notice-detail-page { display: grid; gap: 18px; max-width: 880px; margin: 0 auto; }
.back-button { justify-self: start; }
article { padding: clamp(26px, 5vw, 54px); background: #fff; border: 1px solid #e4ebf4; border-radius: 22px; }
.published-time { margin: 0 0 14px; color: #8492a6; font-size: 14px; }
h1 { margin: 0 0 28px; color: #16315c; font-size: clamp(30px, 5vw, 46px); line-height: 1.3; }
.plain-content { color: #334e70; font-size: 17px; line-height: 1.95; white-space: pre-wrap; word-break: break-word; }
</style>

