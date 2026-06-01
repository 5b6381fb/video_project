/**
 * useSubfolderGroups — 可复用组合式函数
 *
 * 将视频列表按 subfolder 字段分组。
 * 根目录文件（subfolder 为 null/undefined/空字符串）排在最前，
 * 子文件夹组按名称字母序排列。
 *
 * @param {import('vue').Ref<Array>|Array} videosRef — 视频列表的 ref 或计算属性
 * @returns {import('vue').ComputedRef<Array<{name: string|null, videos: Array}>>}
 *
 * 用法：
 *   import { useSubfolderGroups } from '../composables/useSubfolderGroups'
 *   const groups = useSubfolderGroups(videos)
 */
import { computed } from 'vue'

export function useSubfolderGroups(videosRef) {
  return computed(() => {
    const map = new Map()
    for (const v of videosRef.value) {
      const key = v.subfolder || ''   // null/undefined/空字符串 → 根目录组
      if (!map.has(key)) map.set(key, [])
      map.get(key).push(v)
    }

    // 根目录组
    const root = map.get('') || []
    map.delete('')

    // 子文件夹组按名称排序
    const subfolders = [...map.entries()]
      .sort((a, b) => a[0].localeCompare(b[0]))

    const result = []
    if (root.length) result.push({ name: null, videos: root })
    for (const [name, vids] of subfolders) {
      result.push({ name, videos: vids })
    }
    return result
  })
}
