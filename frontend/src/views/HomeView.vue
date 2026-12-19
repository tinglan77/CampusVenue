<script setup>
import { computed, onMounted, ref } from 'vue'

import { getMyStats } from '../api'
import { useAuthStore } from '../stores/auth'

const authStore = useAuthStore()
const roleLabel = computed(() => (authStore.isAdmin ? '管理员' : '普通用户'))
const personalStats = ref(null)
const statsError = ref('')

onMounted(async () => {
  try {
    personalStats.value = await getMyStats()
  } catch (error) {
    statsError.value = error.message || '个人预约统计加载失败'
  }
})
</script>

<template>
  <main class="home">
    <section class="hero">
      <div class="brand-mark" aria-hidden="true">校</div>
      <p class="eyebrow">CAMPUSVENUE · 校园公共空间服务</p>
      <h1>你好，{{ authStore.displayName }}</h1>
      <p class="subtitle">
        欢迎回到校场通。登录状态已通过后端实时验证，你可以安全地继续使用受保护的校园空间服务。
      </p>

      <div class="connection-card">
        <div>
          <span class="connection-label">当前登录账号</span>
          <div class="connection-status">
            <span class="status-dot online" aria-hidden="true"></span>
            <strong>@{{ authStore.user?.username }}</strong>
          </div>
        </div>
        <el-tag :type="authStore.isAdmin ? 'warning' : 'success'" effect="dark">
          {{ roleLabel }}
        </el-tag>
      </div>
    </section>

    <section class="account-grid" aria-label="账号信息">
      <article>
        <span>账号状态</span>
        <strong>{{ authStore.user?.status === 'ACTIVE' ? '已启用' : '不可用' }}</strong>
      </article>
      <article>
        <span>用户编号</span>
        <strong>#{{ authStore.user?.id }}</strong>
      </article>
      <article>
        <span>角色代码</span>
        <strong>{{ authStore.user?.role?.code }}</strong>
      </article>
    </section>

    <section class="personal-stats" aria-label="我的预约统计">
      <div class="section-title">
        <h2>我的预约概览</h2>
        <RouterLink to="/my-reservations">查看全部预约 →</RouterLink>
      </div>
      <el-alert v-if="statsError" :title="statsError" type="error" :closable="false" />
      <el-skeleton v-else-if="!personalStats" :rows="2" animated />
      <div v-else class="personal-grid">
        <div><span>全部</span><strong>{{ personalStats.total }}</strong></div>
        <div><span>待审核</span><strong>{{ personalStats.pending }}</strong></div>
        <div><span>已通过</span><strong>{{ personalStats.approved }}</strong></div>
        <div><span>已完成</span><strong>{{ personalStats.completed }}</strong></div>
        <div><span>已取消</span><strong>{{ personalStats.cancelled }}</strong></div>
        <div><span>已评价</span><strong>{{ personalStats.reviewed }}</strong></div>
      </div>
    </section>

    <section class="roadmap" aria-label="项目方向">
      <article>
        <span>01</span>
        <h2>查场地</h2>
        <p>按空间类型、容量与设施筛选合适的校园场地。</p>
      </article>
      <article>
        <span>02</span>
        <h2>约时段</h2>
        <p>选择日期与时段，提交预约并跟踪审核状态。</p>
      </article>
      <article>
        <span>03</span>
        <h2>智推荐</h2>
        <p>在核心预约流程稳定后，引入自然语言场地推荐。</p>
      </article>
    </section>
  </main>
</template>

<style scoped>
.home {
  width: min(1120px, calc(100% - 40px));
  margin: 0 auto;
  padding: 72px 0 56px;
}

.hero {
  position: relative;
  overflow: hidden;
  padding: clamp(32px, 6vw, 72px);
  color: #f8fbff;
  background:
    radial-gradient(circle at 88% 12%, rgb(125 211 252 / 26%), transparent 27%),
    linear-gradient(135deg, #102a56 0%, #174b82 60%, #0f766e 130%);
  border-radius: 28px;
  box-shadow: 0 24px 60px rgb(30 64 175 / 16%);
}

.brand-mark {
  display: grid;
  width: 48px;
  height: 48px;
  margin-bottom: 28px;
  color: #0f3b68;
  font-size: 22px;
  font-weight: 800;
  place-items: center;
  background: #e0f2fe;
  border-radius: 14px;
}

.eyebrow {
  margin: 0 0 12px;
  color: #bae6fd;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.12em;
}

h1 {
  margin: 0;
  font-size: clamp(52px, 8vw, 88px);
  line-height: 1.04;
  letter-spacing: 0.04em;
}

.subtitle {
  max-width: 660px;
  margin: 24px 0 42px;
  color: #dbeafe;
  font-size: clamp(16px, 2vw, 19px);
  line-height: 1.85;
}

.connection-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  max-width: 660px;
  padding: 18px 20px;
  background: rgb(255 255 255 / 11%);
  border: 1px solid rgb(255 255 255 / 16%);
  border-radius: 18px;
  backdrop-filter: blur(8px);
}

.connection-label {
  display: block;
  margin-bottom: 7px;
  color: #bfdbfe;
  font-size: 12px;
  letter-spacing: 0.06em;
}

.connection-status {
  display: flex;
  align-items: center;
  gap: 9px;
}

.status-dot {
  width: 10px;
  height: 10px;
  background: #fbbf24;
  border-radius: 50%;
  box-shadow: 0 0 0 4px rgb(251 191 36 / 16%);
}

.status-dot.online {
  background: #4ade80;
  box-shadow: 0 0 0 4px rgb(74 222 128 / 16%);
}

.status-dot.offline {
  background: #fb7185;
  box-shadow: 0 0 0 4px rgb(251 113 133 / 16%);
}

.roadmap {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 18px;
  margin-top: 22px;
}

.account-grid {
  display: grid;
  margin-top: 22px;
  grid-template-columns: repeat(3, 1fr);
  gap: 18px;
}

.account-grid article {
  display: flex;
  align-items: flex-start;
  flex-direction: column;
  padding: 22px 24px;
  background: #fff;
  border: 1px solid #e7edf5;
  border-radius: 18px;
  gap: 8px;
}

.account-grid span {
  color: #718096;
  font-size: 13px;
}

.account-grid strong {
  color: #16315c;
  font-size: 19px;
}

.personal-stats {
  margin-top: 22px;
}

.section-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.section-title h2 {
  margin: 0;
  color: #16315c;
  font-size: 20px;
}

.section-title a {
  color: #0f5d95;
  font-weight: 700;
  text-decoration: none;
}

.personal-grid {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 10px;
}

.personal-grid div {
  display: grid;
  padding: 16px;
  background: #fff;
  border: 1px solid #e7edf5;
  border-radius: 14px;
  gap: 6px;
}

.personal-grid span {
  color: #718096;
  font-size: 13px;
}

.personal-grid strong {
  color: #0f5d95;
  font-size: 25px;
}

.roadmap article {
  min-height: 190px;
  padding: 26px;
  background: #fff;
  border: 1px solid #e7edf5;
  border-radius: 20px;
}

.roadmap span {
  color: #0d9488;
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.08em;
}

.roadmap h2 {
  margin: 32px 0 10px;
  color: #172554;
  font-size: 21px;
}

.roadmap p {
  margin: 0;
  color: #64748b;
  line-height: 1.75;
}

@media (max-width: 760px) {
  .home {
    width: min(100% - 28px, 1120px);
    padding-top: 24px;
  }

  .connection-card {
    align-items: flex-start;
    flex-direction: column;
    gap: 18px;
  }

  .roadmap {
    grid-template-columns: 1fr;
  }

  .account-grid {
    grid-template-columns: 1fr;
  }

  .personal-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}
</style>

