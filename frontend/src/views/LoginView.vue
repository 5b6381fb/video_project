<template>
  <n-card class="login-card">
    <n-gradient-text type="error" :size="28" style="font-weight:900;letter-spacing:-1px;display:block;text-align:center;margin-bottom:24px">
      MyFlix
    </n-gradient-text>
    <n-form ref="formRef" :model="form" :rules="rules" @submit.prevent="onSubmit">
      <n-form-item path="username" label="用户名">
        <n-input v-model:value="form.username" placeholder="请输入用户名" />
      </n-form-item>
      <n-form-item path="password" label="密码">
        <n-input v-model:value="form.password" type="password" placeholder="请输入密码" @keyup.enter="onSubmit" />
      </n-form-item>
      <n-button type="error" block attr-type="submit" :loading="loading" style="margin-top:8px">
        登录
      </n-button>
    </n-form>
    <n-alert v-if="error" type="error" style="margin-top:12px">{{ error }}</n-alert>
  </n-card>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { NCard, NForm, NFormItem, NInput, NButton, NGradientText, NAlert } from 'naive-ui'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()
const formRef = ref(null)
const loading = ref(false)
const error = ref('')

const form = reactive({
  username: '',
  password: '',
})

const rules = {
  username: [{ required: true, message: '请输入用户名' }],
  password: [{ required: true, message: '请输入密码' }],
}

async function onSubmit() {
  error.value = ''
  loading.value = true
  try {
    await auth.login(form.username, form.password)
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail || '登录失败'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-card {
  width: 380px;
  background: rgba(30,30,30,0.9) !important;
  border: 1px solid #333 !important;
}
</style>
