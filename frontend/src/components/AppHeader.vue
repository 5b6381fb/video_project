<template>
  <n-layout-header bordered class="app-header">
    <div class="header-left">
      <n-gradient-text type="error" :size="22" style="font-weight:900;letter-spacing:-1px;cursor:pointer" @click="$router.push('/')">
        MyFlix
      </n-gradient-text>
      <n-menu
        mode="horizontal"
        :value="currentRoute"
        :options="menuOptions"
        @update:value="onMenuChange"
        style="background:transparent"
      />
    </div>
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

function renderIcon(icon) { return () => h(NIcon, null, { default: () => h(icon) }) }

const menuOptions = [
  { label: '首页', key: 'Home', icon: renderIcon(HomeOutline) },
  { label: '分类管理', key: 'CategoryManage', icon: renderIcon(FolderOpenOutline) },
]

const currentRoute = computed(() => route.name)

function onMenuChange(key) {
  if (key === 'Home') router.push('/')
  else if (key === 'CategoryManage') router.push('/categories/manage')
}

function onLogout() {
  auth.logout()
  router.push('/login')
}
</script>

<style scoped>
.app-header {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  z-index: 100;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  height: 64px;
  background: rgba(20,20,20,0.95) !important;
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
