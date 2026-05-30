<template>
  <div class="home">
    <HeroBanner :video="latestVideo" />
    <div class="home-content">
      <n-alert v-if="categories.length === 0" type="info" title="还没有分类" style="margin: 0 24px">
        前往 <n-button text type="error" @click="$router.push('/categories/manage')">分类管理</n-button> 添加第一个分类并扫描视频。
      </n-alert>
      <CategoryRow
        v-for="cat in categories"
        :key="cat.id"
        :category="cat"
        :videos="categoryVideos[cat.id] || []"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { NAlert, NButton } from 'naive-ui'
import { categoriesAPI, videosAPI, statsAPI } from '../api'
import HeroBanner from '../components/HeroBanner.vue'
import CategoryRow from '../components/CategoryRow.vue'

const categories = ref([])
const categoryVideos = ref({})
const stats = ref(null)

const latestVideo = computed(() => {
  if (!stats.value?.total_videos) return null
  // Find the first category with videos and return its first video
  for (const cat of categories.value) {
    const vids = categoryVideos.value[cat.id]
    if (vids && vids.length) return vids[0]
  }
  return null
})

onMounted(async () => {
  const [catRes, statsRes] = await Promise.all([
    categoriesAPI.list(),
    statsAPI.get(),
  ])
  categories.value = catRes.data
  stats.value = statsRes.data

  // Fetch first few videos per category
  await Promise.all(
    categories.value.map(async (cat) => {
      const { data } = await videosAPI.list({ category_id: cat.id, page_size: 12 })
      categoryVideos.value[cat.id] = data.items
    }),
  )
})
</script>
