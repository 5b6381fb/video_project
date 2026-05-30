/**
 * 认证状态管理（Pinia Store）
 *
 * 管理 JWT Token 和当前用户信息。
 * Token 持久化到 localStorage，页面刷新后自动恢复登录态。
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authAPI } from '../api'

export const useAuthStore = defineStore('auth', () => {
  // ===== 状态 =====
  const token = ref(localStorage.getItem('token') || '')  // JWT Token（从 localStorage 恢复）
  const user = ref(null)  // 当前用户信息（{username, valid}）

  // ===== 计算属性 =====
  const isAuthenticated = computed(() => !!token.value)  // 是否有有效的 Token

  // ===== 操作 =====

  /**
   * 登录：调用 API 获取 Token，存入 localStorage，获取用户信息
   */
  async function login(username, password) {
    const { data } = await authAPI.login({ username, password })
    token.value = data.access_token
    localStorage.setItem('token', data.access_token)  // 持久化
    await fetchUser()
  }

  /**
   * 获取当前用户信息：调用 /auth/check 验证 Token
   */
  async function fetchUser() {
    try {
      const { data } = await authAPI.check()
      user.value = data
    } catch {
      // Token 无效 → 自动登出
      logout()
    }
  }

  /**
   * 登出：清除 Token 和用户信息
   */
  function logout() {
    token.value = ''
    user.value = null
    localStorage.removeItem('token')
  }

  return { token, user, isAuthenticated, login, fetchUser, logout }
})
