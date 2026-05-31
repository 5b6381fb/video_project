<!--
  视频播放页 — hls.js + JIT HLS

  预热前 2 段（GPU 并行 ~0.4s）→ hls.js 即时开播
-->
<template>
  <div class="player-page" v-if="video">
    <div class="player-container">
      <!-- 加载中遮罩 -->
      <div v-if="loading" class="loading-overlay">
        <n-spin size="large" />
        <p>加载中...</p>
      </div>
      <video
        ref="playerRef"
        controls autoplay
        :style="{width:'100%',height:'auto',maxHeight:'70vh',background:'#000'}"
        @playing="onPlaying"
        @ended="onEnded"
      />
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
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { NTag, NButton, NSpin } from 'naive-ui'
import { videosAPI } from '../api'
import Hls from 'hls.js'

const route = useRoute()
const playerRef = ref(null)
const video = ref(null)
const loading = ref(true)
let hls = null

const hlsPlaylistURL = (id) => `/api/hls/${id}/playlist.m3u8`

const tagList = computed(() =>
  video.value?.tags?.split(',').filter(Boolean).map(t => t.trim()) || []
)

function onPlaying() {
  loading.value = false
}

onMounted(async () => {
  const id = parseInt(route.params.id)
  const { data } = await videosAPI.get(id)
  video.value = data
  await nextTick()

  const el = playerRef.value
  if (!el) return

  // 预热前 2 段（GPU 并行编码 ~0.4s），再启动 hls.js（确保段已缓存）
  await Promise.all([
    fetch(`/api/hls/${id}/segment/seg_00000.ts`).catch(() => {}),
    fetch(`/api/hls/${id}/segment/seg_00001.ts`).catch(() => {}),
  ])

  if (Hls.isSupported()) {
    hls = new Hls({
      maxBufferLength: 30,
      maxMaxBufferLength: 60,
      maxBufferSize: 60 * 1000 * 1000,
      enableWorker: true,
      startPosition: 0,
    })
    hls.loadSource(hlsPlaylistURL(id))
    hls.attachMedia(el)

    hls.on(Hls.Events.MANIFEST_PARSED, () => {
      hls.startLoad(0)
      el.play().catch(() => {})
    })

    hls.on(Hls.Events.ERROR, (_event, data) => {
      if (data.fatal) {
        if (data.type === Hls.ErrorTypes.NETWORK_ERROR) {
          hls.startLoad()
        } else if (data.type === Hls.ErrorTypes.MEDIA_ERROR) {
          hls.recoverMediaError()
        } else {
          destroyHLS()
        }
      }
    })
  } else if (el.canPlayType('application/vnd.apple.mpegurl')) {
    el.src = hlsPlaylistURL(id)
    el.play().catch(() => {})
  }

  await videosAPI.update(id, {}).catch(() => {})
})

function destroyHLS() {
  if (hls) { hls.destroy(); hls = null }
}

onUnmounted(() => {
  destroyHLS()
  if (playerRef.value) {
    playerRef.value.pause()
    playerRef.value.removeAttribute('src')
    playerRef.value.load()
  }
})

function onEnded() {
  if (video.value) video.value.play_count++
}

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

<style scoped>
.player-page { max-width: 1200px; margin: 0 auto; padding: 16px; }
.player-container {
  position: relative;
  border-radius: 8px; overflow: hidden;
  margin-bottom: 20px; background: #000;
  min-height: 200px;
}
.loading-overlay {
  position: absolute; inset: 0;
  display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  z-index: 10; gap: 12px;
  color: #aaa; font-size: 14px;
}
.player-info h1 { font-size: 24px; color: #fff; margin-bottom: 12px; }
.info-meta {
  display: flex; align-items: center; gap: 16px;
  flex-wrap: wrap; margin-bottom: 12px;
}
.info-stat { color: #999; font-size: 13px; }
.info-desc {
  color: #bbb; font-size: 14px; line-height: 1.6;
  margin-bottom: 16px;
}
</style>
