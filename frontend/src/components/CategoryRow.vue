<!--
  分类横向滚动行组件（Netflix 风格）

  增强版：按子文件夹分组展示。
  如果分类内存在子文件夹，则每个子文件夹显示为一个独立的横向滚动行；
  根目录的文件显示在默认行。

  鼠标中键在滚动区时只水平滚动（不触发页面上下滚动）。
-->
<template>
  <div class="category-row" v-if="groups.length">
    <!-- 分类标题：点击进入分类视频列表页 -->
    <h3 class="row-title" @click="$router.push(`/category/${category.id}`)">
      {{ category.name }}
      <span class="row-arrow">›</span>
    </h3>

    <!-- 逐组渲染：每个子文件夹一个横向滚动行 -->
    <div v-for="(group, idx) in groups" :key="idx" class="subfolder-group">
      <!-- 子文件夹名称（根目录组不显示标题） -->
      <div v-if="group.name" class="subfolder-title">
        <span class="subfolder-icon">📁</span>
        {{ group.name }}
      </div>
      <!-- 水平滚动容器（@wheel 手动处理，仅在有效滚动时 preventDefault，支持触摸板手势） -->
      <div
        class="row-scroll"
        @wheel="onWheel"
      >
        <VideoCard v-for="v in group.videos" :key="v.id" :video="v" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { toRef } from 'vue'
import VideoCard from './VideoCard.vue'
import { useSubfolderGroups } from '../composables/useSubfolderGroups'

const props = defineProps({
  category: Object,  // 分类对象
  videos: Array,     // 该分类下的视频列表
})

/** 将视频按 subfolder 字段分组 */
const videosRef = toRef(props, 'videos')
const groups = useSubfolderGroups(videosRef)

/**
 * 鼠标滚轮 → 水平滚动
 *
 * 将垂直滚轮转换为水平滚动；触摸板双指水平滑动由浏览器原生 overflow-x:auto 处理。
 * 仅在确实发生了水平滚动时才 preventDefault（不阻断触摸板手势）。
 */
function onWheel(e) {
  const el = e.currentTarget
  if (!el) return

  // 判断是垂直滚轮还是水平触摸板手势
  const isVertical = Math.abs(e.deltaY) > Math.abs(e.deltaX)

  if (isVertical) {
    // 垂直滚轮 → 水平滚动容器
    const delta = Math.sign(e.deltaY) * 240
    // 仅在容器可滚动时阻止页面上下滚动
    const canScrollRight = el.scrollLeft + el.clientWidth < el.scrollWidth
    const canScrollLeft = el.scrollLeft > 0
    if ((delta > 0 && canScrollRight) || (delta < 0 && canScrollLeft)) {
      e.preventDefault()
      el.scrollLeft += delta
    }
  }
  // 水平触摸板手势：不干预，浏览器原生 overflow-x:auto 处理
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
  color: #e50914;
}

/* 子文件夹分组 */
.subfolder-group { margin-bottom: 20px; }
.subfolder-title {
  font-size: 14px; font-weight: 600;
  color: #aaa;
  margin: 0 0 6px 24px;
  display: flex; align-items: center; gap: 6px;
}
.subfolder-icon { font-size: 14px; }

.row-scroll {
  display: flex; gap: 8px;
  overflow-x: auto;
  padding: 0 24px 8px;
  scroll-behavior: smooth;
}
.row-scroll::-webkit-scrollbar { height: 4px; }
.row-scroll::-webkit-scrollbar-thumb { background: #444; border-radius: 2px; }
</style>
