<!--
  视频播放页
  - hls.js 播放 HLS 流，自动降级到直连流
  - 显示时长/文件大小/播放次数等元数据
  - HLS 生成时显示加载动画
-->
<template>
  <div class="player-page" v-if="video">
    <div class="player-container">
      <!-- HLS 生成中的加载动画 -->
      <div v-if="hlsStatus === 'generating'" class="hls-loading">
        <n-spin size="large" />
        <p>正在生成 HLS 流，请稍候...</p>
      </div>
      <!-- HLS 失败提示：已自动切到直连模式 -->
      <div v-if="hlsStatus === 'error'" class="hls-error">
        <n-alert type="warning" title="HLS 生成失败">
          已自动切换到直流模式。你可以
          <n-button text type="error" size="tiny" @click="retryHLS">重试</n-button>
        </n-alert>
      </div>
      <!-- 视频元素（hls.js 或原生接管） -->
      <video
        ref="playerRef"
        controls autoplay
        :style="{width:'100%',height:'auto',maxHeight:'70vh',background:'#000',display:hlsStatus === 'generating' ? 'none' : 'block'}"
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
        <n-tag type="success" size="tiny" v-if="hlsStatus === 'ready'">HLS</n-tag>  <!-- HLS 模式标识 -->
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
const playerRef = ref(null)                                           // video 元素引用
const video = ref(null)                                               // 视频元数据
const hlsStatus = ref('init')                                         // HLS 状态：init → generating → ready/error
let hls = null                                                        // hls.js 实例

/** 标签列表（逗号分隔字符串 → 数组） */
const tagList = computed(() =>
  video.value?.tags?.split(',').filter(Boolean).map(t => t.trim()) || []
)

const hlsPlaylistURL = (id) => `/api/hls/${id}/playlist.m3u8`        // HLS 播放列表 URL
const directStreamURL = (id) => `/api/stream/${id}`                   // 直连视频流 URL

/**
 * 初始化 HLS 播放器
 * - Chrome/Edge/Firefox → hls.js
 * - Safari → 原生 HLS（canPlayType 检测）
 * - 都不支持 → 降级到直连流
 */
function initHLS(videoId) {
  const el = playerRef.value
  if (!el) return

  const playlistURL = hlsPlaylistURL(videoId)

  if (Hls.isSupported()) {
    // hls.js 支持的浏览器（Chrome/Edge/Firefox）
    hls = new Hls({
      maxBufferLength: 30,    // 最大缓冲 30 秒
      maxMaxBufferLength: 60, // 极限缓冲 60 秒
      enableWorker: true,     // 启用 Web Worker 解码
    })
    hls.loadSource(playlistURL)
    hls.attachMedia(el)

    // m3u8 解析完成 → 自动播放
    hls.on(Hls.Events.MANIFEST_PARSED, () => {
      hlsStatus.value = 'ready'
      el.play().catch(() => {})
    })

    // 错误处理
    hls.on(Hls.Events.ERROR, (_event, data) => {
      if (data.fatal) {
        if (data.type === Hls.ErrorTypes.NETWORK_ERROR) {
          // 网络错误 → 尝试恢复加载
          hls.startLoad()
        } else if (data.type === Hls.ErrorTypes.MEDIA_ERROR) {
          // 媒体错误 → 尝试恢复解码器
          hls.recoverMediaError()
        } else {
          // 其他致命错误 → 降级到直连流
          destroyHLS()
          fallbackToDirect(videoId)
        }
      }
    })
  } else if (el.canPlayType('application/vnd.apple.mpegurl')) {
    // Safari：原生 HLS 支持
    el.src = playlistURL
    hlsStatus.value = 'ready'
    el.play().catch(() => {})
  } else {
    // 完全不支持 → 直连流
    fallbackToDirect(videoId)
  }
}

/** 降级到 HTTP Range 直连流 */
function fallbackToDirect(videoId) {
  hlsStatus.value = 'error'
  const el = playerRef.value
  if (!el) return
  el.src = directStreamURL(videoId)
  el.play().catch(() => {})
}

/** 销毁 hls.js 实例 */
function destroyHLS() {
  if (hls) {
    hls.destroy()
    hls = null
  }
}

/** 重试 HLS（force=true 触发重新生成） */
async function retryHLS() {
  hlsStatus.value = 'generating'
  destroyHLS()
  const id = parseInt(route.params.id)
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

  // 等待 v-if 渲染出 video 元素后再初始化播放器
  await nextTick()

  hlsStatus.value = 'generating'
  initHLS(id)

  // 播放次数 +1（失败静默忽略）
  await videosAPI.update(id, {}).catch(() => {})
})

// 组件卸载 → 销毁 HLS 实例并清理 video 元素
onUnmounted(() => {
  destroyHLS()
  if (playerRef.value) {
    playerRef.value.pause()
    playerRef.value.removeAttribute('src')
    playerRef.value.load()
  }
})

/** 视频播放完毕回调 */
function onEnded() {
  if (video.value) video.value.play_count++
}

/** 格式化秒数为 h:mm:ss 或 m:ss */
function formatDuration(sec) {
  if (!sec) return '--'
  const h = Math.floor(sec / 3600)
  const m = Math.floor((sec % 3600) / 60)
  const s = Math.floor(sec % 60)
  if (h) return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  return `${m}:${String(s).padStart(2, '0')}`
}

/** 格式化字节数为可读大小（GB/MB/KB） */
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
  margin-bottom: 20px;
  background: #000;
  min-height: 300px;
}
.hls-loading {
  position: absolute; inset: 0;
  display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  z-index: 10; gap: 16px;
  color: #aaa; font-size: 14px;
}
.hls-error {
  position: absolute; top: 12px;
  left: 50%; transform: translateX(-50%);
  z-index: 10; max-width: 500px;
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
