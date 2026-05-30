<!--
  视频编辑页
  - 可修改标题、描述、标签
  - 保存后跳转回播放页
-->
<template>
  <div class="page" v-if="video">
    <h2>编辑视频信息</h2>
    <n-form :model="form" label-placement="left" label-width="100">
      <!-- 标题 -->
      <n-form-item label="标题">
        <n-input v-model:value="form.title" />
      </n-form-item>
      <!-- 描述（多行文本） -->
      <n-form-item label="描述">
        <n-input v-model:value="form.description" type="textarea" :autosize="{minRows:3}" />
      </n-form-item>
      <!-- 标签（逗号分隔） -->
      <n-form-item label="标签">
        <n-input v-model:value="form.tags" placeholder="用逗号分隔，如：科幻,冒险,高分" />
      </n-form-item>
      <!-- 操作按钮 -->
      <n-form-item>
        <n-button type="error" :loading="saving" @click="onSave">保存</n-button>
        <n-button style="margin-left:12px" @click="$router.back()">取消</n-button>
      </n-form-item>
    </n-form>
    <n-alert v-if="error" type="error" style="margin-top:12px">{{ error }}</n-alert>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NForm, NFormItem, NInput, NButton, NAlert, useMessage } from 'naive-ui'
import { videosAPI } from '../api'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const video = ref(null)     // 原始视频数据
const saving = ref(false)   // 保存中状态
const error = ref('')       // 错误消息

// 编辑表单（初始值从视频数据加载）
const form = reactive({ title: '', description: '', tags: '' })

// 加载视频数据并填充表单
onMounted(async () => {
  const { data } = await videosAPI.get(parseInt(route.params.id))
  video.value = data
  form.title = data.title
  form.description = data.description
  form.tags = data.tags
})

/** 保存编辑：提交到 API，成功后跳回播放页 */
async function onSave() {
  saving.value = true
  error.value = ''
  try {
    await videosAPI.update(video.value.id, {
      title: form.title,
      description: form.description,
      tags: form.tags,
    })
    message.success('保存成功')
    router.push(`/video/${video.value.id}`)  // 回到播放页
  } catch (e) {
    error.value = e.response?.data?.detail || '保存失败'
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.page { max-width: 700px; margin: 0 auto; padding: 24px; }
h2 { color: #fff; margin-bottom: 24px; }
</style>
