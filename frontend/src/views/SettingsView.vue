<!--
  设置页面
  - 修改登录密码（需验证旧密码）
-->
<template>
  <div class="page">
    <h2>设置</h2>
    <n-card title="修改密码" style="max-width:500px">
      <n-form :model="form" :rules="rules">
        <n-form-item label="旧密码" path="oldPassword">
          <n-input v-model:value="form.oldPassword" type="password" />
        </n-form-item>
        <n-form-item label="新密码" path="newPassword">
          <n-input v-model:value="form.newPassword" type="password" />
        </n-form-item>
        <n-button type="error" :loading="loading" @click="onSubmit">修改密码</n-button>
      </n-form>
      <!-- 操作结果提示 -->
      <n-alert v-if="msg" :type="msgType" style="margin-top:12px">{{ msg }}</n-alert>
    </n-card>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { NCard, NForm, NFormItem, NInput, NButton, NAlert } from 'naive-ui'
import { authAPI } from '../api'

const form = reactive({ oldPassword: '', newPassword: '' })
const rules = {
  oldPassword: [{ required: true, message: '请输入旧密码' }],
  newPassword: [{ required: true, min: 4, message: '新密码至少4位' }],
}
const loading = ref(false)     // 提交中状态
const msg = ref('')            // 操作结果消息
const msgType = ref('success') // 消息类型（success/error）

/** 提交修改密码 */
async function onSubmit() {
  loading.value = true
  msg.value = ''
  try {
    await authAPI.changePassword({
      old_password: form.oldPassword,
      new_password: form.newPassword,
    })
    msg.value = '密码已修改'
    msgType.value = 'success'
    form.oldPassword = ''; form.newPassword = ''  // 清空表单
  } catch (e) {
    msg.value = e.response?.data?.detail || '修改失败'
    msgType.value = 'error'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.page { max-width: 700px; margin: 0 auto; padding: 24px; }
h2 { color: #fff; margin-bottom: 24px; }
</style>
