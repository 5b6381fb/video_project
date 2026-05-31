<!--
  视频播放页 — Vidstack 播放器 + JIT HLS
-->
<template>
  <div class="player-page" v-if="video">
    <div class="player-container">
      <media-player
        ref="playerRef"
        :title="video.title"
        controls
        autoplay
        @provider-change="onProviderChange"
      >
        <media-provider></media-provider>
      </media-player>
    </div>

    <div class="player-info">
      <h1>{{ video.title }}</h1>
      <div class="info-meta">
        <n-tag v-for="t in tagList" :key="t" size="small" style="margin-right:4px">{{ t }}</n-tag>
        <span class="info-stat">🕐 {{ formatDuration(video.duration) }}</span>
        <span class="info-stat">📦 {{ formatSize(video.file_size) }}</span>
        <span class="info-stat">▶ {{ video.play_count }} 次播放</span>
        <n-tag type="success" size="tiny">HLS</n-tag>
      </div>
      <p v-if="video.description" class="info-desc">{{ video.description }}</p>
      <n-button @click="$router.push(`/video/${video.id}/edit`)">编辑信息</n-button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { NTag, NButton } from 'naive-ui'
import { videosAPI } from '../api'
import Hls from 'hls.js'

// 全局注入 hls.js（Vidstack 自动检测并使用）
window.Hls = Hls

// 注册 Vidstack 全局播放器（含 media-player / media-provider）
import 'vidstack/global/player'

const route = useRoute()
const playerRef = ref(null)
const video = ref(null)

const hlsPlaylistURL = (id) => `/api/hls/${id}/playlist.m3u8`

const tagList = computed(() =>
  video.value?.tags?.split(',').filter(Boolean).map(t => t.trim()) || []
)

/** 配置 Vidstack HLS 参数 */
function onProviderChange(event) {
  const provider = event.detail
  if (provider?.type === 'hls') {
    provider.config = {
      maxBufferLength: 30,
      maxMaxBufferLength: 60,
      enableWorker: true,
      startPosition: 0,
    }
  }
}

onMounted(async () => {
  const id = parseInt(route.params.id)
  const { data } = await videosAPI.get(id)
  video.value = data

  // 预热前 2 段（GPU 并行 ~0.4s）
  await Promise.all([
    fetch(`/api/hls/${id}/segment/seg_00000.ts`).catch(() => {}),
    fetch(`/api/hls/${id}/segment/seg_00001.ts`).catch(() => {}),
  ])

  // 设置播放源
  const player = playerRef.value
  if (player) {
    player.src = {
      src: hlsPlaylistURL(id),
      type: 'application/x-mpegurl',
    }
  }

  await videosAPI.update(id, {}).catch(() => {})
})

function formatDuration(sec) {
  if (!sec) return '--'
  const h = Math.floor(sec / 3600)
  const m = Math.floor((sec % 3600) / 60)
  const s = Math.floor(sec % 60)
  if (h) return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  return `${m}:${String(s).padStart(2, '0')}`
}

function formatSize(bytes) {
  if (!bytes) return '--'
  if (bytes > 1e9) return `${(bytes / 1e9).toFixed(1)} GB`
  if (bytes > 1e6) return `${(bytes / 1e6).toFixed(1)} MB`
  return `${(bytes / 1e3).toFixed(0)} KB`
}
</script>

<style>
media-player { --media-brand: #e50914; width: 100%; display: block; }
media-player:not([audio]) { max-height: 70vh; }
</style>

<style scoped>
.player-page { max-width: 1200px; margin: 0 auto; padding: 16px; }
.player-container {
  border-radius: 8px; overflow: hidden;
  margin-bottom: 20px; background: #000;
}
.player-info h1 { font-size: 24px; color: #fff; margin-bottom: 12px; }
.info-meta { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 12px; }
.info-stat { color: #999; font-size: 13px; }
.info-desc { color: #bbb; font-size: 14px; line-height: 1.6; margin-bottom: 16px; }
</style>
