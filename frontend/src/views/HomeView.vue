<!--
  首页仪表盘
  - HeroBanner 展示最新视频
  - 按分类横向滚动展示视频行（Netflix 风格）
  - 无分类时显示空状态提示
-->
<template>
  <div class="home">
    <!-- 顶部主横幅：展示最新添加的视频 -->
    <HeroBanner :video="latestVideo" />
    <div class="home-content">
      <!-- 空状态：还没有分类 -->
      <n-alert v-if="categories.length === 0" type="info" title="还没有分类" style="margin: 0 24px">
        前往
        <n-button text type="error" @click="$router.push('/categories/manage')">分类管理</n-button>
        添加第一个分类并扫描视频。
      </n-alert>
      <!-- 分类视频行 -->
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

const categories = ref([])              // 分类列表
const categoryVideos = ref({})          // 每个分类下的视频（{categoryId: [videos]}）
const stats = ref(null)                 // 统计数据

/** 最新添加的视频（第一个有视频的分类的第一项） */
const latestVideo = computed(() => {
  if (!stats.value?.total_videos) return null
  for (const cat of categories.value) {
    const vids = categoryVideos.value[cat.id]
    if (vids && vids.length) return vids[0]
  }
  return null
})

// 初始化：加载分类列表 + 统计数据 + 每个分类的前 12 个视频
onMounted(async () => {
  const [catRes, statsRes] = await Promise.all([
    categoriesAPI.list(),
    statsAPI.get(),
  ])
  categories.value = catRes.data
  stats.value = statsRes.data

  // 并行加载各分类的视频
  await Promise.all(
    categories.value.map(async (cat) => {
      const { data } = await videosAPI.list({ category_id: cat.id, page_size: 12 })
      categoryVideos.value[cat.id] = data.items
    }),
  )
})
</script>
