<script setup>
import { ElMessage } from 'element-plus'
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '../stores/auth'

const authStore = useAuthStore()
const route = useRoute()
const router = useRouter()
const adminMode = ref(authStore.isAdmin && route.path.startsWith('/admin'))

watch(
  () => route.path,
  (currentPath) => {
    adminMode.value = authStore.isAdmin && currentPath.startsWith('/admin')
  },
)

watch(
  () => authStore.isAdmin,
  (isAdmin) => {
    if (!isAdmin) adminMode.value = false
  },
)

function toggleAdminMode() {
  adminMode.value
    ? router.push({ name: 'home' })
    : router.push({ name: 'admin' })
}

function logout() {
  authStore.logout()
  ElMessage.success('已退出登录')
  router.replace({ name: 'login' })
}
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <RouterLink class="brand" to="/">
        <span class="brand-mark">校</span>
        <span>校场通</span>
      </RouterLink>
      <nav :aria-label="adminMode ? '管理员导航' : '用户导航'">
        <template v-if="adminMode && authStore.isAdmin">
          <RouterLink
            to="/admin"
            active-class="nav-parent"
            exact-active-class="router-link-exact-active"
          >
            运营概览
          </RouterLink>
          <RouterLink to="/admin/venues">场地管理</RouterLink>
          <RouterLink to="/admin/categories">分类管理</RouterLink>
          <RouterLink to="/admin/facilities">设施管理</RouterLink>
          <RouterLink to="/admin/reservations">预约审核</RouterLink>
          <RouterLink to="/admin/users">用户管理</RouterLink>
          <RouterLink to="/admin/notices">公告管理</RouterLink>
        </template>
        <template v-else>
          <RouterLink
            to="/"
            active-class="nav-parent"
            exact-active-class="router-link-exact-active"
          >
            工作台
          </RouterLink>
          <RouterLink to="/venues">场地资源</RouterLink>
          <RouterLink to="/my-reservations">我的预约</RouterLink>
          <RouterLink to="/assistant/reservation">AI 预约助手</RouterLink>
          <RouterLink to="/notices">公告</RouterLink>
        </template>
      </nav>
      <el-button
        v-if="authStore.isAdmin"
        class="mode-switch"
        :type="adminMode ? 'primary' : 'default'"
        :plain="!adminMode"
        @click="toggleAdminMode"
      >
        <span class="mode-dot" :class="{ active: adminMode }" aria-hidden="true"></span>
        {{ adminMode ? '返回用户模式' : '管理员模式' }}
      </el-button>
      <div class="account">
        <div class="account-copy">
          <strong>{{ authStore.displayName }}</strong>
          <span>{{ authStore.isAdmin ? '管理员' : '普通用户' }}</span>
        </div>
        <el-button plain @click="logout">退出登录</el-button>
      </div>
    </header>
    <main class="content">
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.app-shell {
  min-height: 100vh;
}

.topbar {
  position: sticky;
  z-index: 10;
  top: 0;
  display: grid;
  align-items: center;
  padding: 14px max(24px, calc((100vw - 1120px) / 2));
  background: rgb(255 255 255 / 90%);
  border-bottom: 1px solid #e5edf6;
  backdrop-filter: blur(16px);
  grid-template-areas: "brand nav mode account";
  grid-template-columns: auto minmax(0, 1fr) auto auto;
  gap: 20px;
}

.brand {
  grid-area: brand;
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: #0f2e5a;
  font-weight: 800;
  text-decoration: none;
}

.brand-mark {
  display: grid;
  width: 36px;
  height: 36px;
  color: #fff;
  background: #165a92;
  border-radius: 10px;
  place-items: center;
}

nav {
  grid-area: nav;
  display: flex;
  min-width: 0;
  overflow-x: auto;
  scrollbar-width: none;
  gap: 8px;
}

nav::-webkit-scrollbar {
  display: none;
}

nav a {
  flex: 0 0 auto;
  padding: 9px 14px;
  color: #52627a;
  font-weight: 600;
  text-decoration: none;
  border-radius: 10px;
  white-space: nowrap;
}

nav a.router-link-active:not(.nav-parent),
nav a.router-link-exact-active {
  color: #0f5d95;
  background: #e8f4fb;
}

.mode-switch {
  grid-area: mode;
  white-space: nowrap;
}

.mode-dot {
  width: 7px;
  height: 7px;
  margin-right: 7px;
  background: #94a3b8;
  border-radius: 50%;
}

.mode-dot.active {
  background: #4ade80;
  box-shadow: 0 0 0 3px rgb(74 222 128 / 18%);
}

.account {
  grid-area: account;
  display: flex;
  align-items: center;
  gap: 14px;
}

.account-copy {
  display: flex;
  align-items: flex-end;
  flex-direction: column;
  line-height: 1.25;
}

.account-copy span {
  color: #718096;
  font-size: 12px;
}

.content {
  width: min(1120px, calc(100% - 40px));
  margin: 0 auto;
  padding: 48px 0 64px;
}

@media (max-width: 820px) {
  .topbar {
    padding: 12px 16px;
    grid-template-areas:
      "brand mode account"
      "nav nav nav";
    grid-template-columns: auto 1fr auto;
    gap: 10px 12px;
  }

  nav {
    width: 100%;
    padding-bottom: 2px;
  }

  .mode-switch {
    justify-self: end;
  }

  .account {
    justify-content: flex-end;
  }

  .account-copy {
    display: none;
  }

  .content {
    width: min(100% - 28px, 1120px);
    padding-top: 28px;
  }
}
</style>

