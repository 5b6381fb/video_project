<!--
  视频播放页 — hls.js 播放器 + JIT HLS

  流程：
    1. 页面载入 → 获取 m3u8（0ms，Python 即时计算）
    2. hls.js 加载 HLS 流 → 请求 seg_00000.ts → 后端 JIT GPU 编码（0.4s）
    3. 播放中 → 自动预取后续段 → 边播边生成
    4. 拖动进度条 → 后端仅生成目标段 → 即刻播放
-->
<template>
  <div class="player-page" v-if="video">
    <div class="player-container">
      <video
        ref="playerRef"
        controls autoplay
        :style="{width:'100%',height:'auto',maxHeight:'70vh',background:'#000'}"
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
import { NTag, NButton } from 'naive-ui'
import { videosAPI } from '../api'
import Hls from 'hls.js'

const route = useRoute()
const playerRef = ref(null)
const video = ref(null)
let hls = null

const hlsPlaylistURL = (id) => `/api/hls/${id}/playlist.m3u8`

const tagList = computed(() =>
  video.value?.tags?.split(',').filter(Boolean).map(t => t.trim()) || []
)

onMounted(async () => {
  const id = parseInt(route.params.id)
  const { data } = await videosAPI.get(id)
  video.value = data
  await nextTick()

  const el = playerRef.value
  if (!el) return

  // 预热前 5 段：JIT 并行生成（~0.4s/段 × 5 并行 = ~0.5s 全部就绪）
  // 确保 hls.js 启动时有足够的初始缓冲
  await Promise.all(
    [0, 1, 2, 3, 4].map(i =>
      fetch(`/api/hls/${id}/segment/seg_0000${i}.ts`).catch(() => {})
    )
  )

  if (Hls.isSupported()) {
    hls = new Hls({
      maxBufferLength: 15,
      maxMaxBufferLength: 30,
      maxBufferSize: 60 * 1000 * 1000,
      maxBufferHole: 2,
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
  border-radius: 8px; overflow: hidden;
  margin-bottom: 20px; background: #000;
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
