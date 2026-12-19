<script setup>
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AuthLayout from '../layouts/AuthLayout.vue'
import { useAuthStore } from '../stores/auth'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const formRef = ref()
const submitting = ref(false)
const errorMessage = ref('')
const registered = route.query.registered === '1'

const form = reactive({
  username: typeof route.query.username === 'string' ? route.query.username : '',
  password: '',
})

const rules = {
  username: [{ required: true, message: '请输入账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }],
}

function redirectTarget() {
  const target = route.query.redirect
  if (typeof target === 'string' && target.startsWith('/') && !target.startsWith('//')) {
    return target
  }
  return { name: 'home' }
}

async function submit() {
  errorMessage.value = ''
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    await authStore.login({ username: form.username.trim(), password: form.password })
    await router.replace(redirectTarget())
  } catch (error) {
    errorMessage.value = error.message || '登录失败，请稍后重试'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <AuthLayout
    eyebrow="WELCOME BACK"
    title="登录你的校园空间账户"
    description="使用校场通账号进入工作台，继续管理你的校园场地服务。"
  >
    <div class="auth-form-wrap">
      <div class="form-heading">
        <p>账号登录</p>
        <h2>欢迎回来</h2>
        <span>请输入注册时使用的账号和密码。</span>
      </div>

      <el-alert
        v-if="registered"
        class="form-alert"
        title="注册成功，请使用新账号登录"
        type="success"
        :closable="false"
        show-icon
      />
      <el-alert
        v-if="errorMessage"
        class="form-alert"
        :title="errorMessage"
        type="error"
        :closable="false"
        show-icon
      />

      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        size="large"
        @submit.prevent="submit"
      >
        <el-form-item label="账号" prop="username">
          <el-input
            v-model="form.username"
            autocomplete="username"
            maxlength="50"
            placeholder="请输入用户名"
          />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input
            v-model="form.password"
            autocomplete="current-password"
            placeholder="请输入密码"
            show-password
            type="password"
            @keyup.enter="submit"
          />
        </el-form-item>
        <el-button
          class="submit-button"
          type="primary"
          native-type="submit"
          :loading="submitting"
        >
          登录
        </el-button>
      </el-form>

      <p class="form-link">
        还没有账号？
        <RouterLink to="/register">立即注册</RouterLink>
      </p>
    </div>
  </AuthLayout>
</template>

<style scoped>
.form-heading {
  margin-bottom: 26px;
}

.form-heading p {
  margin: 0 0 8px;
  color: #0f766e;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.12em;
}

.form-heading h2 {
  margin: 0 0 8px;
  color: #16315c;
  font-size: 30px;
}

.form-heading span {
  color: #718096;
  font-size: 14px;
}

.form-alert {
  margin-bottom: 18px;
}

.submit-button {
  width: 100%;
  margin-top: 8px;
}

.form-link {
  margin: 24px 0 0;
  color: #718096;
  text-align: center;
}

.form-link a {
  color: #0f5d95;
  font-weight: 700;
  text-decoration: none;
}
</style>

