<template>
  <n-config-provider :theme="darkTheme">
    <n-message-provider>
      <div v-if="auth.isAuthenticated" class="app-layout">
        <AppHeader />
        <main class="app-main">
          <router-view />
        </main>
      </div>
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
if (auth.isAuthenticated) {
  auth.fetchUser()
}
</script>

<style>
.app-layout {
  min-height: 100vh;
  background: #141414;
  color: #fff;
}
.app-main {
  padding-top: 64px;
  min-height: calc(100vh - 64px);
}
.app-guest {
  min-height: 100vh;
  background: #141414;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
