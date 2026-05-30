<template>
  <div class="player-page" v-if="video">
    <div class="player-container">
      <!-- Loading overlay while HLS generates -->
      <div v-if="hlsStatus === 'generating'" class="hls-loading">
        <n-spin size="large" />
        <p>正在生成 HLS 流，请稍候...</p>
      </div>
      <div v-if="hlsStatus === 'error'" class="hls-error">
        <n-alert type="warning" title="HLS 生成失败">
          已自动切换到直流模式。你可以
          <n-button text type="error" size="tiny" @click="retryHLS">重试</n-button>
        </n-alert>
      </div>
      <video
        ref="playerRef"
        controls
        autoplay
        :style="{width:'100%',height:'auto',maxHeight:'70vh',background:'#000',display:hlsStatus === 'generating' ? 'none' : 'block'}"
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
        <n-tag type="success" size="tiny" v-if="hlsStatus === 'ready'">HLS</n-tag>
      </div>
      <p v-if="video.description" class="info-desc">{{ video.description }}</p>
      <n-button @click="$router.push(`/video/${video.id}/edit`)">编辑信息</n-button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { NTag, NButton, NSpin, NAlert } from 'naive-ui'
import { videosAPI } from '../api'
import Hls from 'hls.js'

const route = useRoute()
const playerRef = ref(null)
const video = ref(null)
const hlsStatus = ref('init') // init | generating | ready | error
let hls = null

const tagList = computed(() =>
  video.value?.tags?.split(',').filter(Boolean).map(t => t.trim()) || []
)

const hlsPlaylistURL = (id) => `/api/hls/${id}/playlist.m3u8`
const directStreamURL = (id) => `/api/stream/${id}`

function initHLS(videoId) {
  const el = playerRef.value
  if (!el) return

  const playlistURL = hlsPlaylistURL(videoId)

  if (Hls.isSupported()) {
    // Use hls.js on Chrome/Firefox/Edge
    hls = new Hls({
      maxBufferLength: 30,
      maxMaxBufferLength: 60,
      enableWorker: true,
    })
    hls.loadSource(playlistURL)
    hls.attachMedia(el)

    hls.on(Hls.Events.MANIFEST_PARSED, () => {
      hlsStatus.value = 'ready'
      el.play().catch(() => {})
    })

    hls.on(Hls.Events.ERROR, (_event, data) => {
      if (data.fatal) {
        const type = data.type
        if (type === Hls.ErrorTypes.NETWORK_ERROR) {
          // Network error -> try to recover
          console.warn('HLS network error, trying to recover...')
          hls.startLoad()
        } else if (type === Hls.ErrorTypes.MEDIA_ERROR) {
          console.warn('HLS media error, trying to recover...')
          hls.recoverMediaError()
        } else {
          // Other fatal -> fallback to direct stream
          console.error('HLS fatal error, falling back to direct stream:', data)
          destroyHLS()
          fallbackToDirect(videoId)
        }
      }
    })
  } else if (el.canPlayType('application/vnd.apple.mpegurl')) {
    // Safari: native HLS support
    el.src = playlistURL
    hlsStatus.value = 'ready'
    el.play().catch(() => {})
  } else {
    // No HLS support at all -> direct stream
    fallbackToDirect(videoId)
  }
}

function fallbackToDirect(videoId) {
  hlsStatus.value = 'error'
  const el = playerRef.value
  if (!el) return
  el.src = directStreamURL(videoId)
  el.play().catch(() => {})
}

function destroyHLS() {
  if (hls) {
    hls.destroy()
    hls = null
  }
}

async function retryHLS() {
  hlsStatus.value = 'generating'
  destroyHLS()
  const id = parseInt(route.params.id)

  // Trigger HLS generation with force=true
  try {
    await fetch(hlsPlaylistURL(id) + '?force=1')
    hlsStatus.value = 'init'
    initHLS(id)
  } catch (e) {
    fallbackToDirect(id)
  }
}

onMounted(async () => {
  const id = parseInt(route.params.id)
  const { data } = await videosAPI.get(id)
  video.value = data

  // Wait for v-if to render the video element before attaching HLS
  await nextTick()

  hlsStatus.value = 'generating'
  initHLS(id)

  // Increment play count
  await videosAPI.update(id, {}).catch(() => {})
})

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
  border-radius: 8px;
  overflow: hidden;
  margin-bottom: 20px;
  background: #000;
  min-height: 300px;
}
.hls-loading {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  z-index: 10;
  gap: 16px;
  color: #aaa;
  font-size: 14px;
}
.hls-error {
  position: absolute;
  top: 12px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 10;
  max-width: 500px;
}
.player-info h1 { font-size: 24px; color: #fff; margin-bottom: 12px; }
.info-meta { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 12px; }
.info-stat { color: #999; font-size: 13px; }
.info-desc { color: #bbb; font-size: 14px; line-height: 1.6; margin-bottom: 16px; }
</style>
