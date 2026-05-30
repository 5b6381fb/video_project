<template>
  <div class="page">
    <div class="page-header">
      <h2>分类管理</h2>
      <n-button type="error" @click="showCreate = true">添加分类</n-button>
    </div>

    <n-data-table :columns="columns" :data="categories" :bordered="false" />

    <!-- Create Modal -->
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

    <!-- Edit Modal -->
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
const categories = ref([])
const showCreate = ref(false)
const showEdit = ref(false)
const creating = ref(false)
const updating = ref(false)
const editId = ref(null)

const form = reactive({ name: '', folder_path: '' })
const rules = {
  name: [{ required: true, message: '请输入分类名称' }],
  folder_path: [{ required: true, message: '请输入文件夹路径' }],
}
const editForm = reactive({ name: '' })

const columns = [
  { title: '名称', key: 'name' },
  { title: '路径', key: 'folder_path', ellipsis: { tooltip: true } },
  { title: '视频数', key: 'video_count', width: 80 },
  {
    title: '操作', key: 'actions', width: 200,
    render(row) {
      return h('div', { style: 'display:flex;gap:8px' }, [
        h(NButton, { size: 'small', onClick: () => onEdit(row) }, { default: () => '编辑' }),
        h(NButton, { size: 'small', type: 'warning', onClick: () => onScan(row.id), loading: scanning.value === row.id }, { default: () => '扫描' }),
        h(NButton, { size: 'small', type: 'error', onClick: () => onDelete(row.id) }, { default: () => '删除' }),
      ])
    },
  },
]

const scanning = ref(null)

async function load() {
  const { data } = await categoriesAPI.list()
  categories.value = data
}

async function onCreate() {
  creating.value = true
  try {
    await categoriesAPI.create({ name: form.name, folder_path: form.folder_path, sort_order: 0 })
    showCreate.value = false
    form.name = ''; form.folder_path = ''
    message.success('分类已创建')
    await load()
  } catch (e) {
    message.error(e.response?.data?.detail || '创建失败')
  } finally { creating.value = false }
}

function onEdit(row) {
  editId.value = row.id
  editForm.name = row.name
  showEdit.value = true
}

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
