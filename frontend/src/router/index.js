import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/LoginView.vue'),
    meta: { guest: true },
  },
  {
    path: '/',
    name: 'Home',
    component: () => import('../views/HomeView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/category/:id',
    name: 'Category',
    component: () => import('../views/CategoryView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/video/:id',
    name: 'VideoPlay',
    component: () => import('../views/VideoPlayView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/video/:id/edit',
    name: 'VideoEdit',
    component: () => import('../views/VideoEditView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/categories/manage',
    name: 'CategoryManage',
    component: () => import('../views/CategoryManageView.vue'),
    meta: { requiresAuth: true },
  },
  {
    path: '/settings',
    name: 'Settings',
    component: () => import('../views/SettingsView.vue'),
    meta: { requiresAuth: true },
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to, from, next) => {
  const auth = useAuthStore()
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    next('/login')
  } else if (to.meta.guest && auth.isAuthenticated) {
    next('/')
  } else {
    next()
  }
})

export default router
