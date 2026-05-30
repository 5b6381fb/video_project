<!--
  分类管理页面
  - 表格展示所有分类（名称/路径/视频数）
  - 支持：添加（绑定文件夹）、编辑、扫描、删除
-->
<template>
  <div class="page">
    <div class="page-header">
      <h2>分类管理</h2>
      <n-button type="error" @click="showCreate = true">添加分类</n-button>
    </div>

    <!-- 分类数据表格 -->
    <n-data-table :columns="columns" :data="categories" :bordered="false" />

    <!-- ====== 添加分类弹窗 ====== -->
    <n-modal v-model:show="showCreate" preset="card" title="添加分类" style="width:500px">
      <n-form :model="form" :rules="rules">
        <n-form-item label="分类名称" path="name">
          <n-input v-model:value="form.name" placeholder="如：电影、剧集" />
        </n-form-item>
        <n-form-item label="文件夹路径" path="folder_path">
          <n-input v-model:value="form.folder_path" placeholder="如：D:\Videos\Movies" />
        </n-form-item>
      </n-form>
      <template #footer>
        <n-button @click="showCreate = false">取消</n-button>
        <n-button type="error" :loading="creating" @click="onCreate">确认添加</n-button>
      </template>
    </n-modal>

    <!-- ====== 编辑分类弹窗 ====== -->
    <n-modal v-model:show="showEdit" preset="card" title="编辑分类" style="width:500px">
      <n-form :model="editForm">
        <n-form-item label="分类名称">
          <n-input v-model:value="editForm.name" />
        </n-form-item>
      </n-form>
      <template #footer>
        <n-button @click="showEdit = false">取消</n-button>
        <n-button type="error" :loading="updating" @click="onUpdate">保存</n-button>
      </template>
    </n-modal>
  </div>
</template>

<script setup>
import { ref, reactive, h, onMounted } from 'vue'
import { NButton, NDataTable, NModal, NForm, NFormItem, NInput, useMessage } from 'naive-ui'
import { categoriesAPI } from '../api'

const message = useMessage()
const categories = ref([])       // 分类列表
const showCreate = ref(false)    // 显示/隐藏添加弹窗
const showEdit = ref(false)      // 显示/隐藏编辑弹窗
const creating = ref(false)      // 创建中
const updating = ref(false)      // 更新中
const editId = ref(null)         // 正在编辑的分类 ID
const scanning = ref(null)       // 正在扫描的分类 ID（用于显示 loading）

// 添加表单
const form = reactive({ name: '', folder_path: '' })
const rules = {
  name: [{ required: true, message: '请输入分类名称' }],
  folder_path: [{ required: true, message: '请输入文件夹路径' }],
}
// 编辑表单
const editForm = reactive({ name: '' })

// 表格列定义
const columns = [
  { title: '名称', key: 'name' },
  { title: '路径', key: 'folder_path', ellipsis: { tooltip: true } },  // 长路径省略 + tooltip
  { title: '视频数', key: 'video_count', width: 80 },
  {
    title: '操作', key: 'actions', width: 200,
    // 自定义渲染：编辑 / 扫描 / 删除 按钮
    render(row) {
      return h('div', { style: 'display:flex;gap:8px' }, [
        h(NButton, { size: 'small', onClick: () => onEdit(row) }, { default: () => '编辑' }),
        h(NButton, {
          size: 'small', type: 'warning',
          onClick: () => onScan(row.id),
          loading: scanning.value === row.id,  // 只给正在扫描的按钮显示 loading
        }, { default: () => '扫描' }),
        h(NButton, { size: 'small', type: 'error', onClick: () => onDelete(row.id) }, { default: () => '删除' }),
      ])
    },
  },
]

/** 加载分类列表 */
async function load() {
  const { data } = await categoriesAPI.list()
  categories.value = data
}

/** 创建分类 */
async function onCreate() {
  creating.value = true
  try {
    await categoriesAPI.create({ name: form.name, folder_path: form.folder_path, sort_order: 0 })
    showCreate.value = false
    form.name = ''; form.folder_path = ''  // 重置表单
    message.success('分类已创建')
    await load()
  } catch (e) {
    message.error(e.response?.data?.detail || '创建失败')
  } finally { creating.value = false }
}

/** 打开编辑弹窗 */
function onEdit(row) {
  editId.value = row.id
  editForm.name = row.name
  showEdit.value = true
}

/** 保存编辑 */
async function onUpdate() {
  updating.value = true
  try {
    await categoriesAPI.update(editId.value, { name: editForm.name })
    showEdit.value = false
    message.success('已更新')
    await load()
  } catch (e) {
    message.error(e.response?.data?.detail || '更新失败')
  } finally { updating.value = false }
}

/** 扫描单个分类 */
async function onScan(id) {
  scanning.value = id
  try {
    const { data } = await categoriesAPI.scanOne(id)
    message.success(`扫描完成，发现 ${data.scanned_files} 个文件`)
    await load()
  } catch (e) {
    message.error(e.response?.data?.detail || '扫描失败')
  } finally { scanning.value = null }
}

/** 删除分类 */
async function onDelete(id) {
  try {
    await categoriesAPI.delete(id)
    message.success('已删除')
    await load()
  } catch (e) {
    message.error(e.response?.data?.detail || '删除失败')
  }
}

onMounted(load)
</script>

<style scoped>
.page { padding: 24px; max-width: 1200px; margin: 0 auto; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
.page-header h2 { color: #fff; margin: 0; }
</style>
