<!--
  分类视频列表页

  增强版：按子文件夹分组展示。
  根目录文件在第一个区域，然后是各子文件夹（按名称排序），
  每个子文件夹有独立的标题和视频网格。
-->
<template>
  <div class="page">
    <!-- 顶部栏：分类名 + 搜索框 -->
    <div class="page-header">
      <h2>{{ category?.name }}</h2>
      <n-input v-model:value="search" placeholder="搜索视频..." style="width:320px" clearable>
        <template #prefix><n-icon><search-outline /></n-icon></template>
      </n-input>
    </div>

    <!-- 分组展示 -->
    <template v-if="groupedVideos.length">
      <div v-for="(group, idx) in groupedVideos" :key="idx" class="section">
        <!-- 子文件夹标题（根目录组不显示标题） -->
        <div v-if="group.name" class="section-title">
          <span class="folder-icon">📁</span>
          {{ group.name }}
        </div>
        <!-- 视频网格 -->
        <div class="video-grid">
          <div class="video-grid-item" v-for="v in group.videos" :key="v.id">
            <VideoCard :video="v" />
          </div>
        </div>
      </div>
    </template>
    <!-- 空状态 -->
    <n-empty v-else description="暂无视频" />

    <!-- 分页器 -->
    <n-pagination
      v-if="total > pageSize"
      :page="page" :page-size="pageSize"
      :item-count="total"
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
import { useSubfolderGroups } from '../composables/useSubfolderGroups'

const route = useRoute()
const category = ref(null)
const videos = ref([])      // 当前页视频列表
const total = ref(0)        // 总视频数
const search = ref('')
const page = ref(1)
const pageSize = 48         // 每页 48 个，便于展示子文件夹分组

/** 将视频按 subfolder 字段分组（使用共享 composable） */
const groupedVideos = useSubfolderGroups(videos)

/** 加载分类信息和视频列表 */
async function load() {
  const catId = parseInt(route.params.id)
  const [catRes, vidRes] = await Promise.all([
    categoriesAPI.list(),
    videosAPI.list({
      category_id: catId,
      search: search.value || undefined,
      page: page.value,
      page_size: pageSize,
      sort_by: 'subfolder',  // 按子文件夹分组排序
    }),
  ])
  category.value = catRes.data.find(c => c.id === catId)
  videos.value = vidRes.data.items
  total.value = vidRes.data.total
}

watch(search, () => { page.value = 1; load() })
watch(() => route.params.id, () => { page.value = 1; load() })

function onPage(p) { page.value = p; load() }

onMounted(load)
</script>

<style scoped>
.page { padding: 24px; max-width: 1400px; margin: 0 auto; }
.page-header {
  display: flex; justify-content: space-between; align-items: center;
  margin-bottom: 24px;
}
.page-header h2 { color: #fff; margin: 0; }

/* 分组区域 */
.section { margin-bottom: 32px; }
.section-title {
  font-size: 15px; font-weight: 600;
  color: #ccc;
  margin-bottom: 12px;
  display: flex; align-items: center; gap: 6px;
}
.folder-icon { font-size: 15px; }

/* 响应式网格 */
.video-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 16px;
}
</style>
