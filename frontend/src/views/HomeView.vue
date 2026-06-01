<!--
  首页仪表盘

  改造为分类卡片布局：
  - 只展示分类名称和视频数量，不展示视频封面
  - 点击分类卡片进入该分类的视频列表页（那里才展示封面）
  - 无分类时显示空状态提示
-->
<template>
  <div class="home">
    <div class="home-content">
      <!-- 页面标题 -->
      <div class="page-title">
        <h1>我的视频库</h1>
        <p class="page-subtitle" v-if="stats">共 {{ stats.total_videos }} 个视频</p>
      </div>

      <!-- 空状态：还没有分类 -->
      <n-alert v-if="categories.length === 0" type="info" title="还没有分类" style="margin: 0 24px">
        前往
        <n-button text type="error" @click="$router.push('/categories/manage')">分类管理</n-button>
        添加第一个分类并扫描视频。
      </n-alert>

      <!-- 分类卡片网格 -->
      <div v-else class="category-grid">
        <div
          v-for="cat in categories"
          :key="cat.id"
          class="category-card"
          @click="$router.push(`/category/${cat.id}`)"
        >
          <!-- 封面区：不同分类不同渐变底色（替代视频封面） -->
          <div class="card-cover" :style="{ background: categoryGradient(cat.id) }">
            <span class="card-icon">{{ categoryIcon(cat.name) }}</span>
          </div>
          <!-- 分类信息 -->
          <div class="card-info">
            <div class="card-name">{{ cat.name }}</div>
            <div class="card-count">{{ cat.video_count }} 个视频</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { NAlert, NButton } from 'naive-ui'
import { categoriesAPI, statsAPI } from '../api'

const categories = ref([])
const stats = ref(null)

// 一组柔和的渐变色，按分类 id 循环使用
const GRADIENTS = [
  'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
  'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)',
  'linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)',
  'linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)',
  'linear-gradient(135deg, #fa709a 0%, #fee140 100%)',
  'linear-gradient(135deg, #a18cd1 0%, #fbc2eb 100%)',
  'linear-gradient(135deg, #fccb90 0%, #d57eeb 100%)',
  'linear-gradient(135deg, #e0c3fc 0%, #8ec5fc 100%)',
]

function categoryGradient(id) {
  return GRADIENTS[id % GRADIENTS.length]
}

function categoryIcon(name) {
  // 取分类名的第一个字符作为图标
  return name.charAt(0).toUpperCase()
}

onMounted(async () => {
  const [catRes, statsRes] = await Promise.all([
    categoriesAPI.list(),
    statsAPI.get(),
  ])
  categories.value = catRes.data
  stats.value = statsRes.data
})
</script>

<style scoped>
.home { max-width: 1400px; margin: 0 auto; padding: 32px 24px; }
.home-content { min-height: 60vh; }

/* 页面标题 */
.page-title { margin-bottom: 32px; padding: 0 24px; }
.page-title h1 {
  font-size: 28px; font-weight: 700;
  color: #fff; margin: 0 0 8px 0;
}
.page-subtitle { color: #888; font-size: 14px; margin: 0; }

/* 分类卡片网格 */
.category-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 20px;
  padding: 0 24px;
}

/* 单张分类卡片 */
.category-card {
  border-radius: 12px;
  overflow: hidden;
  background: #1e1e1e;
  cursor: pointer;
  transition: transform 0.25s ease, box-shadow 0.25s ease;
}
.category-card:hover {
  transform: translateY(-6px);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.5);
}

/* 封面区：纯渐变色 + 分类名首字符 */
.card-cover {
  aspect-ratio: 16/9;
  display: flex;
  align-items: center;
  justify-content: center;
}
.card-icon {
  font-size: 48px;
  font-weight: 800;
  color: rgba(255, 255, 255, 0.7);
  text-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
}

/* 信息区 */
.card-info {
  padding: 14px 16px;
}
.card-name {
  font-size: 16px;
  font-weight: 600;
  color: #e5e5e5;
  margin-bottom: 4px;
}
.card-count {
  font-size: 13px;
  color: #888;
}
</style>
