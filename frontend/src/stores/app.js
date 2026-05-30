/**
 * 全局应用状态（Pinia Store）
 *
 * 管理应用级设置，如暗色模式等。
 */
import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useAppStore = defineStore('app', () => {
  // 暗色模式：默认开启（Netflix 风格深色主题）
  const darkMode = ref(true)
  return { darkMode }
})
