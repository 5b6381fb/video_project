<template>
  <div class="category-row" v-if="videos.length">
    <h3 class="row-title" @click="$router.push(`/category/${category.id}`)">
      {{ category.name }}
      <span class="row-arrow">›</span>
    </h3>
    <div class="row-scroll">
      <VideoCard v-for="v in videos" :key="v.id" :video="v" />
    </div>
  </div>
</template>

<script setup>
import VideoCard from './VideoCard.vue'

defineProps({
  category: Object,
  videos: Array,
})
</script>

<style scoped>
.category-row { margin-bottom: 32px; }
.row-title {
  font-size: 18px; font-weight: 700; margin: 0 0 12px 24px;
  color: #e5e5e5; cursor: pointer; display: inline-flex; align-items: center; gap: 4px;
}
.row-title:hover { color: #fff; }
.row-arrow { font-size: 24px; color: #e50914; }
.row-scroll {
  display: flex; gap: 8px; overflow-x: auto;
  padding: 0 24px 8px;
  scroll-behavior: smooth;
}
.row-scroll::-webkit-scrollbar { height: 4px; }
.row-scroll::-webkit-scrollbar-thumb { background: #444; border-radius: 2px; }
</style>
