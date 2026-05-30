<!--
  登录页面
  - 居中卡片式表单，暗色主题
  - 用户名 + 密码 + 错误提示
  - 登录成功后自动跳转首页
-->
<template>
  <n-card class="login-card">
    <!-- MyFlix Logo -->
    <n-gradient-text
      type="error" :size="28"
      style="font-weight:900;letter-spacing:-1px;display:block;text-align:center;margin-bottom:24px"
    >
      MyFlix
    </n-gradient-text>

    <!-- 登录表单 -->
    <n-form ref="formRef" :model="form" :rules="rules" @submit.prevent="onSubmit">
      <n-form-item path="username" label="用户名">
        <n-input v-model:value="form.username" placeholder="请输入用户名" />
      </n-form-item>
      <n-form-item path="password" label="密码">
        <!-- 回车键提交 -->
        <n-input
          v-model:value="form.password"
          type="password"
          placeholder="请输入密码"
          @keyup.enter="onSubmit"
        />
      </n-form-item>
      <n-button
        type="error" block
        attr-type="submit"
        :loading="loading"
        style="margin-top:8px"
      >
        登录
      </n-button>
    </n-form>

    <!-- 错误提示 -->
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
const loading = ref(false)  // 登录加载状态
const error = ref('')        // 错误消息

// 表单数据
// 默认填充账号密码，直接点登录即可
const form = reactive({
  username: 'admin',
  password: 'admin123',
})

// 表单验证规则
const rules = {
  username: [{ required: true, message: '请输入用户名' }],
  password: [{ required: true, message: '请输入密码' }],
}

/** 提交登录 */
async function onSubmit() {
  error.value = ''
  loading.value = true
  try {
    await auth.login(form.username, form.password)
    router.push('/')  // 成功 → 跳转首页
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
  background: rgba(30,30,30,0.9) !important;  /* 半透明暗色卡片 */
  border: 1px solid #333 !important;
}
</style>
