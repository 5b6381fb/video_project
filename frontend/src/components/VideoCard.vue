<template>
  <div class="video-card" @click="$router.push(`/video/${video.id}`)">
    <div class="video-card-poster">
      <img v-if="coverSrc" :src="coverSrc" alt="" />
      <div v-else class="video-card-placeholder">
        <n-icon size="32"><play-circle-outline /></n-icon>
      </div>
      <div class="video-card-overlay">
        <n-icon size="40"><play-circle /></n-icon>
      </div>
      <div v-if="video.play_progress > 0 && video.duration > 0" class="progress-bar">
        <div class="progress-fill" :style="{width: progressPct + '%'}"></div>
      </div>
    </div>
    <div class="video-card-title">{{ video.title }}</div>
    <div class="video-card-meta">{{ formatDuration(video.duration) }}</div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { NIcon } from 'naive-ui'
import { PlayCircleOutline, PlayCircle } from '@vicons/ionicons5'
import { coverURL } from '../api'

const props = defineProps({ video: Object })
const coverSrc = computed(() => props.video.cover_image ? coverURL(props.video.id) : null)
const progressPct = computed(() => {
  if (!props.video.duration) return 0
  return Math.min(100, (props.video.play_progress / props.video.duration) * 100)
})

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
.video-card:hover { transform: scale(1.05); }
.video-card-poster {
  position: relative;
  aspect-ratio: 16/9;
  background: #2a2a2a;
  border-radius: 6px;
  overflow: hidden;
}
.video-card-poster img {
  width: 100%; height: 100%; object-fit: cover;
}
.video-card-placeholder {
  display: flex; align-items: center; justify-content: center;
  width: 100%; height: 100%; color: #555;
}
.video-card-overlay {
  position: absolute; inset: 0;
  display: flex; align-items: center; justify-content: center;
  background: rgba(0,0,0,0.4); opacity: 0; transition: opacity 0.2s;
  color: #e50914;
}
.video-card:hover .video-card-overlay { opacity: 1; }
.progress-bar {
  position: absolute; bottom: 0; left: 0; right: 0; height: 3px; background: rgba(255,255,255,0.2);
}
.progress-fill { height: 100%; background: #e50914; }
.video-card-title {
  margin-top: 8px; font-size: 13px; color: #e5e5e5;
  overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
}
.video-card-meta { font-size: 11px; color: #777; margin-top: 2px; }
</style>
