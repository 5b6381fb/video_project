<!--
  MyFlix 根组件
  - 包裹 Naive UI 暗色主题（ConfigProvider + MessageProvider）
  - 已登录 → 显示 AppHeader 导航 + 主内容区
  - 未登录 → 居中显示登录页（guest 布局）
-->
<template>
  <!-- Naive UI 配置提供者：注入暗色主题 -->
  <n-config-provider :theme="darkTheme">
    <!-- Naive UI 消息提供者：全局消息弹出（useMessage 依赖） -->
    <n-message-provider>
      <!-- 已登录：完整布局（顶栏 + 内容） -->
      <div v-if="auth.isAuthenticated" class="app-layout">
        <AppHeader />
        <main class="app-main">
          <router-view />
        </main>
      </div>
      <!-- 未登录：居中布局（登录页） -->
      <div v-else class="app-guest">
        <router-view />
      </div>
    </n-message-provider>
  </n-config-provider>
</template>

<script setup>
import { NConfigProvider, NMessageProvider, darkTheme } from 'naive-ui'
import { useAuthStore } from './stores/auth'
import AppHeader from './components/AppHeader.vue'

const auth = useAuthStore()

// 页面刷新时如果已有 Token，自动获取用户信息验证登录态
if (auth.isAuthenticated) {
  auth.fetchUser()
}
</script>

<style>
/* 全站基础布局样式 */
.app-layout {
  min-height: 100vh;
  background: #141414;     /* Netflix 暗色背景 */
  color: #fff;
}
.app-main {
  padding-top: 64px;       /* 留出固定顶栏的高度 */
  min-height: calc(100vh - 64px);
}
.app-guest {
  min-height: 100vh;
  background: #141414;
  display: flex;
  align-items: center;     /* 垂直居中 */
  justify-content: center; /* 水平居中 */
}
</style>
