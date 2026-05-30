/**
 * MyFlix 应用入口 —— Vue 应用初始化
 *
 * 挂载顺序：Pinia（状态管理）→ Vue Router（路由）→ App 组件
 */
import { createApp } from 'vue'
import { createPinia } from 'pinia'
import router from './router'
import App from './App.vue'

// 创建 Vue 应用实例
const app = createApp(App)

// 安装 Pinia 状态管理（全局 store）
app.use(createPinia())

// 安装 Vue Router（SPA 路由）
app.use(router)

// 挂载到 DOM 节点 #app
app.mount('#app')
