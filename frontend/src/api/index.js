/**
 * Axios HTTP 客户端封装 + API 方法集合
 *
 * 功能：
 *   - 自动在请求头注入 JWT Token
 *   - 401 响应自动登出并跳转登录页
 *   - 导出按领域分组的 API 方法（auth、categories、videos、stats）
 *   - 导出流媒体 URL 构建辅助函数
 */
import axios from 'axios'
import { useAuthStore } from '../stores/auth'
import router from '../router'

// 创建 Axios 实例，统一配置
const api = axios.create({
  baseURL: '/api',          // 所有请求自动加 /api 前缀
  timeout: 30000,           // 30 秒超时
})

// ==================== 请求拦截器 ====================
api.interceptors.request.use((config) => {
  const auth = useAuthStore()
  // 已登录 → 自动注入 Bearer Token
  if (auth.token) {
    config.headers.Authorization = `Bearer ${auth.token}`
  }
  return config
})

// ==================== 响应拦截器 ====================
api.interceptors.response.use(
  (res) => res,  // 正常响应：直接透传
  (err) => {
    // 401 未授权 → Token 过期或无效，清除状态并跳转登录
    if (err.response?.status === 401) {
      const auth = useAuthStore()
      auth.logout()
      router.push('/login')
    }
    return Promise.reject(err)
  },
)

// ==================== API 方法集合 ====================

// 认证相关
export const authAPI = {
  login: (data) => api.post('/auth/login', data),           // POST 登录
  check: () => api.get('/auth/check'),                       // GET 验证 Token
  changePassword: (data) => api.put('/auth/password', data), // PUT 修改密码
}

// 分类相关
export const categoriesAPI = {
  list: () => api.get('/categories'),                         // GET 分类列表
  create: (data) => api.post('/categories', data),            // POST 创建分类
  update: (id, data) => api.put(`/categories/${id}`, data),   // PUT 更新分类
  delete: (id) => api.delete(`/categories/${id}`),            // DELETE 删除分类
  scanAll: () => api.post('/categories/scan'),                // POST 全库扫描
  scanOne: (id) => api.post(`/categories/${id}/scan`),        // POST 单分类扫描
}

// 视频相关
export const videosAPI = {
  list: (params) => api.get('/videos', { params }),           // GET 视频列表（含筛选/排序/分页）
  get: (id) => api.get(`/videos/${id}`),                      // GET 视频详情
  update: (id, data) => api.put(`/videos/${id}`, data),       // PUT 更新视频数据
  play: (id) => api.post(`/videos/${id}/play`),               // POST 播放计数 +1
  delete: (id) => api.delete(`/videos/${id}`),                // DELETE 软删除视频
}

// 统计相关
export const statsAPI = {
  get: () => api.get('/stats'),  // GET 统计概览
}

// ==================== 流媒体 URL 辅助函数 ====================
export const streamURL = (videoId) => `/api/stream/${videoId}`                // 直连视频流
export const coverURL = (videoId) => `/api/cover/${videoId}`                  // 视频封面图
export const categoryCoverURL = (catId) => `/api/cover/category/${catId}`     // 分类封面图

export default api
