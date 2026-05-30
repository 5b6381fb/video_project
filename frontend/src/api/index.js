import axios from 'axios'
import { useAuthStore } from '../stores/auth'
import router from '../router'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

api.interceptors.request.use((config) => {
  const auth = useAuthStore()
  if (auth.token) {
    config.headers.Authorization = `Bearer ${auth.token}`
  }
  return config
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401) {
      const auth = useAuthStore()
      auth.logout()
      router.push('/login')
    }
    return Promise.reject(err)
  },
)

// Auth
export const authAPI = {
  login: (data) => api.post('/auth/login', data),
  check: () => api.get('/auth/check'),
  changePassword: (data) => api.put('/auth/password', data),
}

// Categories
export const categoriesAPI = {
  list: () => api.get('/categories'),
  create: (data) => api.post('/categories', data),
  update: (id, data) => api.put(`/categories/${id}`, data),
  delete: (id) => api.delete(`/categories/${id}`),
  scanAll: () => api.post('/categories/scan'),
  scanOne: (id) => api.post(`/categories/${id}/scan`),
}

// Videos
export const videosAPI = {
  list: (params) => api.get('/videos', { params }),
  get: (id) => api.get(`/videos/${id}`),
  update: (id, data) => api.put(`/videos/${id}`, data),
  delete: (id) => api.delete(`/videos/${id}`),
}

// Stats
export const statsAPI = {
  get: () => api.get('/stats'),
}

// Streaming helpers
export const streamURL = (videoId) => `/api/stream/${videoId}`
export const coverURL = (videoId) => `/api/cover/${videoId}`
export const categoryCoverURL = (catId) => `/api/cover/category/${catId}`

export default api
