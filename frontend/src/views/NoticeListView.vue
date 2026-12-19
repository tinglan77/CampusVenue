<script setup>
import { onMounted, ref } from 'vue'

import { getPublicNotices } from '../api'
import { formatCampusDateTime } from '../utils/campus-time'

const loading = ref(false)
const errorMessage = ref('')
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const keyword = ref('')

async function loadNotices() {
  loading.value = true
  errorMessage.value = ''
  try {
    const result = await getPublicNotices({
      page: page.value,
      page_size: pageSize.value,
      keyword: keyword.value,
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

onMounted(loadNotices)
</script>

<template>
  <section class="notice-list-page">
    <div class="page-heading">
      <p>CAMPUS NOTICES</p>
      <h1>校园公告</h1>
      <span>查看平台已发布的场地管理与校园空间通知。</span>
    </div>
    <el-card shadow="never" class="filter-card">
      <div class="filters">
        <el-input v-model="keyword" clearable placeholder="搜索公告标题" @keyup.enter="search" />
        <el-button type="primary" @click="search">搜索</el-button>
      </div>
    </el-card>
    <el-alert v-if="errorMessage" :title="errorMessage" type="error" :closable="false" />
    <el-skeleton v-else-if="loading" :rows="6" animated />
    <el-empty v-else-if="!items.length" description="暂无已发布公告" />
    <div v-else class="notice-list">
      <article v-for="notice in items" :key="notice.id">
        <RouterLink :to="`/notices/${notice.id}`">
          <span>{{ formatCampusDateTime(notice.published_at) }}</span>
          <h2>{{ notice.title }}</h2>
          <p>{{ notice.content.slice(0, 120) }}{{ notice.content.length > 120 ? '…' : '' }}</p>
          <strong>查看全文 →</strong>
        </RouterLink>
      </article>
    </div>
    <div v-if="total > pageSize" class="pagination">
      <el-pagination
        v-model:current-page="page"
        :page-size="pageSize"
        :total="total"
        layout="prev, pager, next"
        @current-change="loadNotices"
      />
    </div>
  </section>
</template>

<style scoped>
.notice-list-page { display: grid; gap: 18px; }
.page-heading p { margin: 0 0 8px; color: #0d9488; font-size: 12px; font-weight: 800; letter-spacing: 0.13em; }
.page-heading h1 { margin: 0 0 8px; color: #16315c; font-size: 38px; }
.page-heading span { color: #64748b; }
.filter-card { border: 1px solid #e4ebf4; border-radius: 18px; }
.filters { display: grid; grid-template-columns: minmax(220px, 1fr) auto; gap: 10px; max-width: 620px; }
.notice-list { display: grid; gap: 14px; }
.notice-list article { background: #fff; border: 1px solid #e4ebf4; border-radius: 18px; }
.notice-list a { display: block; padding: 24px 26px; color: inherit; text-decoration: none; }
.notice-list span { color: #8492a6; font-size: 13px; }
.notice-list h2 { margin: 10px 0; color: #16315c; }
.notice-list p { margin: 0 0 14px; color: #64748b; line-height: 1.7; white-space: pre-wrap; }
.notice-list strong { color: #0f5d95; }
.pagination { display: flex; justify-content: center; }
</style>

