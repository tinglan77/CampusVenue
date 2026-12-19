<script setup>
import { reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import { register } from '../api'
import AuthLayout from '../layouts/AuthLayout.vue'

const router = useRouter()
const formRef = ref()
const submitting = ref(false)
const errorMessage = ref('')

const form = reactive({
  username: '',
  password: '',
  confirmPassword: '',
  real_name: '',
  student_no: '',
  email: '',
  phone: '',
})

function validatePasswordBytes(rule, value, callback) {
  if (value && new TextEncoder().encode(value).length > 72) {
    callback(new Error('密码的 UTF-8 编码不能超过 72 字节'))
    return
  }
  callback()
}

function validateConfirmation(rule, value, callback) {
  if (value !== form.password) {
    callback(new Error('两次输入的密码不一致'))
    return
  }
  callback()
}

const rules = {
  username: [
    { required: true, message: '请输入用户名', trigger: 'blur' },
    { min: 3, max: 50, message: '用户名长度应为 3～50 个字符', trigger: 'blur' },
    { pattern: /^\S+$/, message: '用户名不能包含空白字符', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 8, message: '密码至少需要 8 个字符', trigger: 'blur' },
    { validator: validatePasswordBytes, trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入密码', trigger: 'blur' },
    { validator: validateConfirmation, trigger: ['blur', 'change'] },
  ],
  real_name: [{ max: 50, message: '姓名不能超过 50 个字符', trigger: 'blur' }],
  student_no: [{ max: 32, message: '学号不能超过 32 个字符', trigger: 'blur' }],
  email: [{ type: 'email', message: '请输入有效的邮箱地址', trigger: 'blur' }],
  phone: [{ max: 20, message: '手机号不能超过 20 个字符', trigger: 'blur' }],
}

function optionalValue(value) {
  const normalized = value.trim()
  return normalized || null
}

async function submit() {
  errorMessage.value = ''
  const valid = await formRef.value.validate().catch(() => false)
  if (!valid) return

  submitting.value = true
  try {
    await register({
      username: form.username.trim(),
      password: form.password,
      real_name: optionalValue(form.real_name),
      student_no: optionalValue(form.student_no),
      email: optionalValue(form.email),
      phone: optionalValue(form.phone),
    })
    await router.push({
      name: 'login',
      query: { registered: '1', username: form.username.trim() },
    })
  } catch (error) {
    errorMessage.value = error.message || '注册失败，请检查输入后重试'
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <AuthLayout
    eyebrow="JOIN CAMPUSVENUE"
    title="创建你的普通用户账户"
    description="注册后即可登录校场通。公开注册只创建普通用户，管理员权限由后端角色系统独立管理。"
  >
    <div class="auth-form-wrap">
      <div class="form-heading">
        <p>账号注册</p>
        <h2>开始使用校场通</h2>
        <span>带 * 的项目为必填，其他资料可以稍后补充。</span>
      </div>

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
        @submit.prevent="submit"
      >
        <div class="form-grid">
          <el-form-item label="用户名" prop="username">
            <el-input v-model="form.username" maxlength="50" placeholder="3～50 个字符" />
          </el-form-item>
          <el-form-item label="真实姓名" prop="real_name">
            <el-input v-model="form.real_name" maxlength="50" placeholder="选填" />
          </el-form-item>
          <el-form-item label="学号" prop="student_no">
            <el-input v-model="form.student_no" maxlength="32" placeholder="选填" />
          </el-form-item>
          <el-form-item label="手机号" prop="phone">
            <el-input v-model="form.phone" maxlength="20" placeholder="选填" />
          </el-form-item>
        </div>
        <el-form-item label="邮箱" prop="email">
          <el-input
            v-model="form.email"
            autocomplete="email"
            maxlength="100"
            placeholder="name@example.edu.cn（选填）"
          />
        </el-form-item>
        <div class="form-grid">
          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              autocomplete="new-password"
              placeholder="至少 8 个字符"
              show-password
              type="password"
            />
          </el-form-item>
          <el-form-item label="确认密码" prop="confirmPassword">
            <el-input
              v-model="form.confirmPassword"
              autocomplete="new-password"
              placeholder="再次输入密码"
              show-password
              type="password"
            />
          </el-form-item>
        </div>
        <el-button
          class="submit-button"
          type="primary"
          native-type="submit"
          :loading="submitting"
        >
          创建账号
        </el-button>
      </el-form>

      <p class="form-link">
        已经有账号？
        <RouterLink to="/login">返回登录</RouterLink>
      </p>
    </div>
  </AuthLayout>
</template>

<style scoped>
.form-heading {
  margin-bottom: 24px;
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

.form-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0 16px;
}

.form-alert {
  margin-bottom: 18px;
}

.submit-button {
  width: 100%;
  margin-top: 4px;
}

.form-link {
  margin: 20px 0 0;
  color: #718096;
  text-align: center;
}

.form-link a {
  color: #0f5d95;
  font-weight: 700;
  text-decoration: none;
}

@media (max-width: 560px) {
  .form-grid {
    grid-template-columns: 1fr;
  }
}
</style>

