<!--
  分类视频列表页
  - 顶部显示分类名称 + 搜索框
  - 响应式网格布局展示视频卡片
  - 支持搜索过滤 + 分页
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

    <!-- 视频网格：响应式列数 -->
    <div class="video-grid" v-if="videos.items.length">
      <div class="video-grid-item" v-for="v in videos.items" :key="v.id">
        <VideoCard :video="v" />
      </div>
    </div>
    <!-- 空状态 -->
    <n-empty v-else description="暂无视频" />

    <!-- 分页器：仅当总数超过每页数量时显示 -->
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
const category = ref(null)                    // 当前分类信息
const videos = ref({ items: [], total: 0 })   // 视频分页数据
const search = ref('')                        // 搜索关键词
const page = ref(1)                           // 当前页码
const pageSize = 24                           // 每页显示数量

/** 加载分类信息和视频列表 */
async function load() {
  const catId = parseInt(route.params.id)
  // 并行请求：分类列表 + 视频数据
  const [catRes, vidRes] = await Promise.all([
    categoriesAPI.list(),
    videosAPI.list({
      category_id: catId,
      search: search.value || undefined,  // 空字符串不传
      page: page.value,
      page_size: pageSize,
    }),
  ])
  category.value = catRes.data.find(c => c.id === catId)
  videos.value = vidRes.data
}

// 搜索关键词变化 → 重置到第一页并重新加载
watch(search, () => { page.value = 1; load() })

// 路由参数（分类 ID）变化 → 重新加载
watch(() => route.params.id, load)

/** 分页切换 */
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
/* 响应式网格：自动填充，每项最小 200px */
.video-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: 16px;
}
</style>
