<template>
  <div class="player-page" v-if="video">
    <div class="player-container">
      <video
        ref="playerRef"
        class="video-js vjs-big-play-centered vjs-theme-city"
        preload="auto"
        :style="{width:'100%',height:'auto',maxHeight:'70vh',background:'#000'}"
      />
    </div>
    <div class="player-info">
      <h1>{{ video.title }}</h1>
      <div class="info-meta">
        <n-tag v-for="t in tagList" :key="t" size="small" style="margin-right:4px">{{ t }}</n-tag>
        <span class="info-stat">🕐 {{ formatDuration(video.duration) }}</span>
        <span class="info-stat">📦 {{ formatSize(video.file_size) }}</span>
        <span class="info-stat">▶ {{ video.play_count }} 次播放</span>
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
import { videosAPI, streamURL } from '../api'
import videojs from 'video.js'
import 'video.js/dist/video-js.css'

const route = useRoute()
const playerRef = ref(null)
const video = ref(null)
let player = null

const tagList = computed(() => video.value?.tags?.split(',').filter(Boolean).map(t => t.trim()) || [])

function getMimeType(filename) {
  if (!filename) return 'video/mp4'
  if (filename.endsWith('.mkv')) return 'video/x-matroska'
  if (filename.endsWith('.webm')) return 'video/webm'
  return 'video/mp4'
}

onMounted(async () => {
  const id = parseInt(route.params.id)
  const { data } = await videosAPI.get(id)
  video.value = data

  // Wait for v-if to render the video element
  await nextTick()

  // Initialize video.js player
  if (playerRef.value) {
    player = videojs(playerRef.value, {
      controls: true,
      autoplay: true,
      preload: 'auto',
      fluid: true,
      playbackRates: [0.5, 1, 1.25, 1.5, 2],
      sources: [{
        src: streamURL(id),
        type: getMimeType(data.original_filename),
      }],
    })
  }

  // Increment play count
  await videosAPI.update(id, {}).catch(() => {})
})

onUnmounted(() => {
  if (player) {
    player.dispose()
    player = null
  }
})

function formatDuration(sec) {
  if (!sec) return '--'
  const h = Math.floor(sec / 3600)
  const m = Math.floor((sec % 3600) / 60)
  const s = Math.floor(sec % 60)
  if (h) return `${h}:${String(m).padStart(2,'0')}:${String(s).padStart(2,'0')}`
  return `${m}:${String(s).padStart(2,'0')}`
}

function formatSize(bytes) {
  if (!bytes) return '--'
  if (bytes > 1e9) return `${(bytes/1e9).toFixed(1)} GB`
  if (bytes > 1e6) return `${(bytes/1e6).toFixed(1)} MB`
  return `${(bytes/1e3).toFixed(0)} KB`
}
</script>

<style scoped>
.player-page { max-width: 1200px; margin: 0 auto; padding: 16px; }
.player-container { border-radius: 8px; overflow: hidden; margin-bottom: 20px; }
.player-info h1 { font-size: 24px; color: #fff; margin-bottom: 12px; }
.info-meta { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 12px; }
.info-stat { color: #999; font-size: 13px; }
.info-desc { color: #bbb; font-size: 14px; line-height: 1.6; margin-bottom: 16px; }
</style>
