<!--
  分类横向滚动行组件（Netflix 风格）
  - 显示分类标题（可点击进入分类详情）
  - 水平滚动容器展示该分类下的视频卡片
-->
<template>
  <div class="category-row" v-if="videos.length">
    <!-- 分类标题：点击进入分类视频列表页 -->
    <h3 class="row-title" @click="$router.push(`/category/${category.id}`)">
      {{ category.name }}
      <span class="row-arrow">›</span>  <!-- 右箭头提示 -->
    </h3>
    <!-- 水平滚动容器（鼠标中键左右滚动） -->
    <div class="row-scroll" @wheel="onWheel">
      <VideoCard v-for="v in videos" :key="v.id" :video="v" />
    </div>
  </div>
</template>

<script setup>
import VideoCard from './VideoCard.vue'

const props = defineProps({
  category: Object,  // 分类对象（id, name 等）
  videos: Array,      // 该分类下的视频列表
})

/** 鼠标滚轮 → 水平滚动 */
function onWheel(e) {
  const el = e.currentTarget
  if (!el) return
  const delta = Math.sign(e.deltaY) * 240 // 一次滚轮移动 240px（3倍速）
  el.scrollLeft += delta
}
</script>

<style scoped>
.category-row { margin-bottom: 32px; }
.row-title {
  font-size: 18px; font-weight: 700;
  margin: 0 0 12px 24px;
  color: #e5e5e5;
  cursor: pointer;
  display: inline-flex; align-items: center; gap: 4px;
}
.row-title:hover { color: #fff; }
.row-arrow {
  font-size: 24px;
  color: #e50914;       /* Netflix 红色箭头 */
}
.row-scroll {
  display: flex; gap: 8px;
  overflow-x: auto;     /* 允许水平滚动 */
  padding: 0 24px 8px;
  scroll-behavior: smooth;
}
/* 自定义滚动条样式 */
.row-scroll::-webkit-scrollbar { height: 4px; }
.row-scroll::-webkit-scrollbar-thumb { background: #444; border-radius: 2px; }
</style>
