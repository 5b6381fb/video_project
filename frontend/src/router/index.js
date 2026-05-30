/**
 * Vue Router 路由配置
 *
 * 路由守卫规则：
 *   - requiresAuth 页面 → 未登录自动跳转 /login
 *   - guest 页面（如 /login）→ 已登录自动跳转 /
 *
 * 所有页面组件使用懒加载（动态 import），优化首屏性能。
 */
import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/LoginView.vue'),  // 登录页
    meta: { guest: true },  // 仅未登录用户可访问
  },
  {
    path: '/',
    name: 'Home',
    component: () => import('../views/HomeView.vue'),    // 首页仪表盘
    meta: { requiresAuth: true },  // 需要登录
  },
  {
    path: '/category/:id',
    name: 'Category',
    component: () => import('../views/CategoryView.vue'), // 分类视频列表
    meta: { requiresAuth: true },
  },
  {
    path: '/video/:id',
    name: 'VideoPlay',
    component: () => import('../views/VideoPlayView.vue'), // 视频播放页
    meta: { requiresAuth: true },
  },
  {
    path: '/video/:id/edit',
    name: 'VideoEdit',
    component: () => import('../views/VideoEditView.vue'), // 视频编辑页
    meta: { requiresAuth: true },
  },
  {
    path: '/categories/manage',
    name: 'CategoryManage',
    component: () => import('../views/CategoryManageView.vue'), // 分类管理页
    meta: { requiresAuth: true },
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('../views/SettingsView.vue'), // 设置页
    meta: { requiresAuth: true },
  },
]

const router = createRouter({
  history: createWebHistory(),  // 使用 HTML5 History API，无 # 号
  routes,
})

// 全局前置守卫：在每次路由切换前执行
router.beforeEach((to, from, next) => {
  const auth = useAuthStore()

  // 需要认证的页面 → 未登录则跳登录页
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    next('/login')
  }
  // 游客页面（如 /login）→ 已登录则跳首页
  else if (to.meta.guest && auth.isAuthenticated) {
    next('/')
  }
  // 允许通行
  else {
    next()
  }
})

export default router
