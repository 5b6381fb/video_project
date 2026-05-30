<!--
  视频播放页
  - 直连流（HTTP Range）即时播放，零等待
  - HLS 可选：点击按钮手动触发生成
  - 显示时长/文件大小/播放次数等元数据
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

    <!-- 视频信息区域 -->
    <div class="player-info">
      <h1>{{ video.title }}</h1>
      <div class="info-meta">
        <n-tag v-for="t in tagList" :key="t" size="small" style="margin-right:4px">{{ t }}</n-tag>
        <span class="info-stat">🕐 {{ formatDuration(video.duration) }}</span>
        <span class="info-stat">📦 {{ formatSize(video.file_size) }}</span>
        <span class="info-stat">▶ {{ video.play_count }} 次播放</span>
      </div>
      <p v-if="video.description" class="info-desc">{{ video.description }}</p>
      <n-space>
        <n-button @click="$router.push(`/video/${video.id}/edit`)">编辑信息</n-button>
        <!-- HLS 切换按钮 -->
        <n-button
          v-if="!hlsActive"
          size="small"
          :loading="hlsGenerating"
          :type="hlsReady ? 'success' : 'default'"
          @click="toggleHLS"
        >
          {{ hlsGenerating ? 'HLS 生成中…' : hlsReady ? '切换到 HLS 流' : '生成 HLS 流' }}
        </n-button>
        <n-button v-else size="small" type="warning" @click="switchBackToDirect">
          返回直连流
        </n-button>
      </n-space>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { NTag, NButton, NSpace } from 'naive-ui'
import { videosAPI } from '../api'
import Hls from 'hls.js'

const route = useRoute()
const playerRef = ref(null)
const video = ref(null)

const hlsReady = ref(false)       // HLS 分片已生成完毕
const hlsGenerating = ref(false)  // HLS 正在生成中
const hlsActive = ref(false)      // 当前正在使用 HLS
let hls = null                    // hls.js 实例
let pollTimer = null

const directStreamURL = (id) => `/api/stream/${id}`
const hlsPlaylistURL = (id) => `/api/hls/${id}/playlist.m3u8`

/** 标签列表 */
const tagList = computed(() =>
  video.value?.tags?.split(',').filter(Boolean).map(t => t.trim()) || []
)

/** 切换到 HLS 播放 */
function switchToHLS(videoId, keepPosition = true) {
  const el = playerRef.value
  if (!el || !Hls.isSupported()) return

  const currentTime = keepPosition ? el.currentTime : 0
  const wasPlaying = !el.paused

  destroyHLS()

  hls = new Hls({ maxBufferLength: 30, maxMaxBufferLength: 60, enableWorker: true })
  hls.loadSource(hlsPlaylistURL(videoId))
  hls.attachMedia(el)

  hls.on(Hls.Events.MANIFEST_PARSED, () => {
    hlsActive.value = true
    hlsGenerating.value = false
    el.currentTime = currentTime
    if (wasPlaying) el.play().catch(() => {})
  })

  hls.on(Hls.Events.ERROR, (_event, data) => {
    if (data.fatal && data.type !== Hls.ErrorTypes.NETWORK_ERROR
        && data.type !== Hls.ErrorTypes.MEDIA_ERROR) {
      destroyHLS()
    } else if (data.fatal && data.type === Hls.ErrorTypes.NETWORK_ERROR) {
      hls.startLoad()
    } else if (data.fatal && data.type === Hls.ErrorTypes.MEDIA_ERROR) {
      hls.recoverMediaError()
    }
  })
}

/** 切回直连流 */
function switchBackToDirect() {
  const el = playerRef.value
  const currentTime = el?.currentTime || 0
  const wasPlaying = el && !el.paused

  destroyHLS()

  if (el) {
    el.src = directStreamURL(video.value.id)
    el.currentTime = currentTime
    if (wasPlaying) el.play().catch(() => {})
  }
}

/** 手动触发 HLS 生成/切换 */
async function toggleHLS() {
  const id = video.value.id
  if (hlsReady.value) {
    // 已就绪 → 直接切换
    switchToHLS(id)
    return
  }

  // 未就绪 → 触发生成
  hlsGenerating.value = true
  try {
    const resp = await fetch(`/api/hls/${id}/generate`, { method: 'POST' })
    if (!resp.ok) throw new Error('generate failed')

    // 轮询等待完成
    pollTimer = setInterval(async () => {
      try {
        const r = await fetch(`/api/hls/${id}/status`)
        const data = await r.json()
        if (data.status === 'ready') {
          clearInterval(pollTimer)
          hlsReady.value = true
          switchToHLS(id, false)  // 不保持位置（HLS 首次加载从头开始）
        } else if (data.status === 'error') {
          clearInterval(pollTimer)
          hlsGenerating.value = false
        }
      } catch { /* 网络问题，继续轮询 */ }
    }, 3000)
  } catch {
    hlsGenerating.value = false
  }
}

function destroyHLS() {
  if (hls) {
    hls.destroy()
    hls = null
  }
  hlsActive.value = false
  if (pollTimer) clearInterval(pollTimer)
}

onMounted(async () => {
  const id = parseInt(route.params.id)
  const { data } = await videosAPI.get(id)
  video.value = data

  // 等 v-if 渲染出 video 元素
  await nextTick()

  // 直连流 → 即时播放
  if (playerRef.value) {
    playerRef.value.src = directStreamURL(id)
    playerRef.value.play().catch(() => {})
  }

  // 后台检查 HLS 是否已就绪（不阻塞）
  try {
    const r = await fetch(`/api/hls/${id}/status`)
    const s = await r.json()
    if (s.status === 'ready') hlsReady.value = true
  } catch { /* 忽略 */ }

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
