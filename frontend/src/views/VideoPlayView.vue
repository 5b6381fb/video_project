<!--
  视频播放页 — 纯 HLS（按需分片 + GPU 加速）

  流程：
    1. 页面载入 → 预取播放列表 + 前 4 段（GPU NVENC 并行）
    2. hls.js 加载 playlist.m3u8 → 开始请求 seg_00000.ts → 已缓存，瞬间返回
    3. 播放中 → hls.js 按需请求后续段 → 后端 GPU 即时生成
-->
<template>
  <div class="player-page" v-if="video">
    <div class="player-container">
      <video
        ref="playerRef"
        class="video-js vjs-big-play-centered"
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

/** 标签列表 */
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

  // 触发后台 ffmpeg -c copy 生成全量 HLS
  fetch(`/api/hls/${id}/start`, { method: 'POST' }).catch(() => {})

  // 等 ffmpeg -c copy 全部完成（15-20s for 2h video）
  // 必须等 ENDLIST 出现才能获得 VOD 播放体验
  let ready = false
  for (let i = 0; i < 60; i++) {
    try {
      const r = await fetch(`/api/hls/${id}/status`)
      const s = await r.json()
      if (s.status === 'ready') { ready = true; break }
    } catch {}
    await new Promise(r => setTimeout(r, 500))
  }
  if (!ready) return  // 超时

  if (Hls.isSupported()) {
    hls = new Hls({
      maxBufferLength: 15,
      maxMaxBufferLength: 30,
      maxBufferSize: 60 * 1000 * 1000,
      maxBufferHole: 2,
      enableWorker: true,
    })
    hls.loadSource(hlsPlaylistURL(id))
    hls.attachMedia(el)

    hls.on(Hls.Events.MANIFEST_PARSED, () => {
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
    // Safari 原生 HLS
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
