<!--
  视频卡片组件
  - 点击跳转到视频播放页
  - 有封面图时显示图片，否则显示播放图标占位
  - hover 时显示播放按钮覆层 + 轻微放大效果
  - 底部显示播放进度条（部分观看的视频）
-->
<template>
  <div class="video-card" @click="$router.push(`/video/${video.id}`)">
    <!-- 海报区域：16:9 比例 -->
    <div class="video-card-poster">
      <!-- 封面图（如有） -->
      <img v-if="coverSrc" :src="coverSrc" alt="" />
      <!-- 无封面图时的占位符 -->
      <div v-else class="video-card-placeholder">
        <n-icon size="32"><play-circle-outline /></n-icon>
      </div>
      <!-- hover 时出现的播放按钮覆层 -->
      <div class="video-card-overlay">
        <n-icon size="40"><play-circle /></n-icon>
      </div>
      <!-- 播放进度条：仅部分观看的视频显示 -->
      <div v-if="video.play_progress > 0 && video.duration > 0" class="progress-bar">
        <div class="progress-fill" :style="{width: progressPct + '%'}"></div>
      </div>
    </div>
    <!-- 标题（单行，超出省略） -->
    <div class="video-card-title">{{ video.title }}</div>
    <!-- 时长信息 -->
    <div class="video-card-meta">{{ formatDuration(video.duration) }}</div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { NIcon } from 'naive-ui'
import { PlayCircleOutline, PlayCircle } from '@vicons/ionicons5'
import { coverURL } from '../api'

const props = defineProps({ video: Object })

/** 封面图 URL（有封面则请求 API，无则 null） */
const coverSrc = computed(() =>
  props.video.cover_image ? coverURL(props.video.id) : null
)

/** 播放进度百分比（0-100） */
const progressPct = computed(() => {
  if (!props.video.duration) return 0
  return Math.min(100, (props.video.play_progress / props.video.duration) * 100)
})

/** 格式化秒数为 m:ss 格式 */
function formatDuration(sec) {
  if (!sec) return ''
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${String(s).padStart(2, '0')}`
}
</script>

<style scoped>
.video-card {
  cursor: pointer;
  transition: transform 0.2s;
  min-width: 200px;
}
.video-card:hover { transform: scale(1.05); }  /* hover 放大效果 */
.video-card-poster {
  position: relative;
  aspect-ratio: 16/9;        /* 标准视频比例 */
  background: #2a2a2a;
  border-radius: 6px;
  overflow: hidden;
}
.video-card-poster img {
  width: 100%; height: 100%;
  object-fit: cover;         /* 图片填满容器，裁剪多余部分 */
}
.video-card-placeholder {
  display: flex; align-items: center; justify-content: center;
  width: 100%; height: 100%;
  color: #555;               /* 暗色占位图标 */
}
.video-card-overlay {
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center;
  background: rgba(0,0,0,0.4);
  opacity: 0;                /* 默认隐藏 */
  transition: opacity 0.2s;
  color: #e50914;            /* Netflix 红色 */
}
.video-card:hover .video-card-overlay { opacity: 1; }
.progress-bar {
  position: absolute; bottom: 0; left: 0; right: 0;
  height: 3px;
  background: rgba(255,255,255,0.2);  /* 半透明背景轨道 */
}
.progress-fill {
  height: 100%;
  background: #e50914;       /* 红色进度条 */
}
.video-card-title {
  margin-top: 8px;
  font-size: 13px; color: #e5e5e5;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;  /* 单行省略 */
}
.video-card-meta {
  font-size: 11px; color: #777;
  margin-top: 2px;
}
</style>
