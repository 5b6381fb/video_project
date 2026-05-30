<!--
  首页主海报横幅组件（Netflix 风格 Hero Banner）
  - 展示最近添加视频的大横幅
  - 渐变背景 + 红色"最近添加"标签 + 播放/详情按钮
-->
<template>
  <div v-if="video" class="hero-banner">
    <div class="hero-content">
      <!-- 顶部红色标签 -->
      <div class="hero-badge">最近添加</div>
      <!-- 视频标题（大号） -->
      <h1>{{ video.title }}</h1>
      <!-- 视频描述（如有） -->
      <p v-if="video.description">{{ video.description }}</p>
      <!-- 元数据：时长 / 标签 -->
      <div class="hero-meta">
        <span v-if="video.duration">🕐 {{ formatDuration(video.duration) }}</span>
        <span v-if="video.tags">🏷 {{ video.tags }}</span>
      </div>
      <!-- 操作按钮 -->
      <div class="hero-actions">
        <n-button type="error" size="large" @click="$router.push(`/video/${video.id}`)">
          <template #icon><n-icon><play /></n-icon></template>
          播放
        </n-button>
        <n-button size="large" @click="$router.push(`/video/${video.id}/edit`)">
          <template #icon><n-icon><information-circle /></n-icon></template>
          详情
        </n-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { NButton, NIcon } from 'naive-ui'
import { Play, InformationCircle } from '@vicons/ionicons5'

defineProps({ video: Object })

/** 格式化秒数为可读时长（例如 "2h 30m" 或 "45m"） */
function formatDuration(sec) {
  if (!sec) return ''
  const h = Math.floor(sec / 3600)
  const m = Math.floor((sec % 3600) / 60)
  return h > 0 ? `${h}h ${m}m` : `${m}m`
}
</script>

<style scoped>
.hero-banner {
  background: linear-gradient(135deg, #1a1a2e, #16213e, #0f3460);  /* 深蓝渐变 */
  padding: 60px 40px;
  margin-bottom: 8px;
}
.hero-content { max-width: 560px; }  /* 限制文字宽度 */
.hero-badge {
  color: #e50914; font-size: 12px; font-weight: 700;
  letter-spacing: 2px; margin-bottom: 8px;
  text-transform: uppercase;
}
.hero-content h1 {
  font-size: 36px; font-weight: 800;
  margin: 0 0 12px; color: #fff;
}
.hero-content p {
  font-size: 14px; line-height: 1.6;
  color: #ccc; margin-bottom: 12px;
}
.hero-meta {
  display: flex; gap: 16px;
  color: #aaa; font-size: 12px;
  margin-bottom: 16px;
}
.hero-actions { display: flex; gap: 10px; }
</style>
