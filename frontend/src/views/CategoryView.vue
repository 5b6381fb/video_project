<template>
  <div class="page">
    <div class="page-header">
      <h2>{{ category?.name }}</h2>
      <n-input v-model:value="search" placeholder="搜索视频..." style="width:320px" clearable>
        <template #prefix><n-icon><search-outline /></n-icon></template>
      </n-input>
    </div>

    <div class="video-grid" v-if="videos.items.length">
      <div class="video-grid-item" v-for="v in videos.items" :key="v.id">
        <VideoCard :video="v" />
      </div>
    </div>
    <n-empty v-else description="暂无视频" />

    <n-pagination
      v-if="videos.total > pageSize"
      :page="page" :page-size="pageSize"
      :item-count="videos.total"
      style="margin-top:24px;justify-content:center"
      @update:page="onPage"
    />
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { NInput, NIcon, NPagination, NEmpty } from 'naive-ui'
import { SearchOutline } from '@vicons/ionicons5'
import { categoriesAPI, videosAPI } from '../api'
import VideoCard from '../components/VideoCard.vue'

const route = useRoute()
const category = ref(null)
const videos = ref({ items: [], total: 0 })
const search = ref('')
const page = ref(1)
const pageSize = 24

async function load() {
  const catId = parseInt(route.params.id)
  const [catRes, vidRes] = await Promise.all([
    categoriesAPI.list(),
    videosAPI.list({ category_id: catId, search: search.value || undefined, page: page.value, page_size: pageSize }),
  ])
  category.value = catRes.data.find(c => c.id === catId)
  videos.value = vidRes.data
}

watch(search, () => { page.value = 1; load() })
watch(() => route.params.id, load)
function onPage(p) { page.value = p; load() }
onMounted(load)
</script>

<style scoped>
.page { padding: 24px; max-width: 1400px; margin: 0 auto; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
.page-header h2 { color: #fff; margin: 0; }
.video-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 16px; }
</style>
