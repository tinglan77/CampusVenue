import { createApp } from 'vue'
import { ElMessage } from 'element-plus'
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/message-box/style/css'
import { createPinia } from 'pinia'

import App from './App.vue'
import { configureApiAuth } from './api'
import router from './router'
import { useAuthStore } from './stores/auth'
import './assets/main.css'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)

const authStore = useAuthStore(pinia)
configureApiAuth({
  tokenResolver: () => authStore.token,
  unauthorizedHandler: () => {
    const hadToken = Boolean(authStore.token)
    authStore.clearAuth()
    if (hadToken) {
      ElMessage.warning('登录状态已失效，请重新登录')
    }
  },
  forbiddenHandler: () => {
    ElMessage.warning('没有权限执行此操作')
  },
})

app.use(router).mount('#app')

