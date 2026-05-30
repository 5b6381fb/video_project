<!--
  顶部导航栏组件
  - 固定定位，毛玻璃效果半透明背景
  - MyFlix Logo + Naive UI 水平菜单（首页 / 分类管理）
  - 右侧：设置按钮 + 退出登录按钮
-->
<template>
  <n-layout-header bordered class="app-header">
    <!-- 左侧：Logo + 导航菜单 -->
    <div class="header-left">
      <n-gradient-text
        type="error" :size="22"
        style="font-weight:900;letter-spacing:-1px;cursor:pointer"
        @click="$router.push('/')"
      >
        MyFlix
      </n-gradient-text>
      <!-- 水平导航菜单，高亮当前路由 -->
      <n-menu
        mode="horizontal"
        :value="currentRoute"
        :options="menuOptions"
        @update:value="onMenuChange"
        style="background:transparent"
      />
    </div>

    <!-- 右侧：操作按钮 -->
    <div class="header-right">
      <n-button text @click="$router.push('/settings')">
        <template #icon><n-icon><settings-outline /></n-icon></template>
      </n-button>
      <n-button text @click="onLogout">
        <template #icon><n-icon><log-out-outline /></n-icon></template>
      </n-button>
    </div>
  </n-layout-header>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NLayoutHeader, NMenu, NButton, NIcon, NGradientText } from 'naive-ui'
import { SettingsOutline, LogOutOutline, HomeOutline, FolderOpenOutline, CogOutline } from '@vicons/ionicons5'
import { useAuthStore } from '../stores/auth'
import { h } from 'vue'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

/** 渲染图标辅助函数：将 ionicons5 图标转为 Naive UI NIcon 组件 */
function renderIcon(icon) {
  return () => h(NIcon, null, { default: () => h(icon) })
}

// 导航菜单项定义（key 对应路由 name）
const menuOptions = [
  { label: '首页', key: 'Home', icon: renderIcon(HomeOutline) },
  { label: '分类管理', key: 'CategoryManage', icon: renderIcon(FolderOpenOutline) },
]

// 根据当前路由 name 高亮对应菜单项
const currentRoute = computed(() => route.name)

/** 菜单点击 → 路由跳转 */
function onMenuChange(key) {
  if (key === 'Home') router.push('/')
  else if (key === 'CategoryManage') router.push('/categories/manage')
}

/** 退出登录：清除状态 + 跳转登录页 */
function onLogout() {
  auth.logout()
  router.push('/login')
}
</script>

<style scoped>
.app-header {
  position: fixed;          /* 固定在顶部 */
  top: 0; left: 0; right: 0;
  z-index: 100;             /* 确保在其他内容之上 */
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  height: 64px;
  background: rgba(20,20,20,0.95) !important;  /* 半透明毛玻璃效果 */
  backdrop-filter: blur(10px);
}
.header-left {
  display: flex;
  align-items: center;
  gap: 32px;
}
.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}
</style>
