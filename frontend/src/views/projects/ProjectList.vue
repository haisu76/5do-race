<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Project Archive</p>
        <h1 class="page-title">
          建设项目
          <span class="page-title__count">{{ list.length }} 个</span>
        </h1>
        <p class="page-subtitle">管理在建项目与参赛作品，支持跨届次迭代复用</p>
      </div>
      <div class="page-actions">
        <el-button type="primary" :icon="Plus" @click="onAdd">新增项目</el-button>
      </div>
    </div>

    <div class="toolbar">
      <el-input v-model="filters.keyword" placeholder="搜索项目名称" clearable style="width: 240px" @keyup.enter="loadList" />
      <el-select v-model="filters.category" placeholder="全部分类" clearable style="width: 160px">
        <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
      </el-select>
      <el-select v-model="filters.status" placeholder="全部状态" clearable style="width: 140px">
        <el-option label="迭代中" value="迭代中" />
        <el-option label="已完结" value="已完结" />
        <el-option label="已归档" value="已归档" />
      </el-select>
      <el-button type="primary" @click="loadList">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>
    </div>

    <div v-if="!loading && !list.length" class="panel">
      <div class="empty-state">
        <div class="empty-state__mark"><el-icon><FolderOpened /></el-icon></div>
        <p class="empty-state__title">还没有建设项目</p>
        <p class="empty-state__desc">把在建项目、参赛作品归档到这里，下次参赛时可以直接复用与迭代。</p>
        <el-button type="primary" :icon="Plus" class="empty-state__action" @click="onAdd">新增第一个项目</el-button>
      </div>
    </div>

    <div v-else v-loading="loading" class="card-grid">
      <article
        v-for="item in list"
        :key="item.id"
        class="record-card is-clickable"
        :style="{ '--card-accent': statusColor(item.status) }"
        @click="goDetail(item)"
      >
        <div class="record-card__head">
          <span class="pill" :class="statusClass(item.status)">
            <span class="pill__dot" />{{ item.status }}
          </span>
          <span v-if="item.category" class="pill pill--outline">{{ item.category }}</span>
        </div>

        <h3 class="record-card__title">{{ item.title }}</h3>
        <p class="record-card__desc">{{ item.summary || '暂无简介，点击进入补充项目描述。' }}</p>

        <div class="record-card__chips">
          <span v-for="t in (item.tags || []).slice(0, 4)" :key="t" class="chip">{{ t }}</span>
          <span v-if="!(item.tags || []).length" class="text-muted" style="font-size: 12px">暂无标签</span>
        </div>

        <div class="record-card__foot">
          <span class="project-source">
            <span class="project-source__label">来源</span>
            {{ item.source || '独立创建' }}
          </span>
          <div class="record-card__actions" @click.stop>
            <el-button size="small" link type="primary" @click="goDetail(item)">详情</el-button>
            <el-button size="small" link type="primary" @click="onEdit(item)">编辑</el-button>
            <el-button size="small" link type="danger" @click="onDelete(item)">删除</el-button>
          </div>
        </div>
        <div class="record-updated">更新于 {{ formatDate(item.updated_at) }}</div>
      </article>
    </div>

    <el-dialog v-model="formVisible" :title="editing ? '编辑项目' : '新增项目'" width="660px">
      <el-form :model="form" :rules="rules" ref="formRef" label-width="88px">
        <el-form-item label="项目名称" prop="title">
          <el-input v-model="form.title" placeholder="如：智能安防巡检系统" />
        </el-form-item>
        <el-form-item label="简介">
          <el-input v-model="form.summary" type="textarea" :rows="2" placeholder="一句话说明项目做了什么" />
        </el-form-item>
        <el-form-item label="详细描述">
          <el-input v-model="form.description" type="textarea" :rows="4" placeholder="技术方案、分工、成果等" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="8">
            <el-form-item label="分类">
              <el-input v-model="form.category" placeholder="如：AI、Web" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="8">
            <el-form-item label="状态">
              <el-select v-model="form.status" style="width: 100%">
                <el-option label="迭代中" value="迭代中" />
                <el-option label="已完结" value="已完结" />
                <el-option label="已归档" value="已归档" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="8">
            <el-form-item label="来源">
              <el-select v-model="form.source" clearable style="width: 100%">
                <el-option label="教师参赛" value="教师参赛" />
                <el-option label="指导学生" value="指导学生" />
                <el-option label="独立创建" value="独立创建" />
                <el-option label="参考项目提升" value="参考项目提升" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="标签">
          <el-input
            v-model="form.tagsInput"
            placeholder="多个标签用逗号分隔，如：AI,图像识别,Python"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" @click="onSubmit">保 存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, FolderOpened } from '@element-plus/icons-vue'
import { projectApi } from '@/api'

const router = useRouter()
const list = ref([])
const loading = ref(false)
const filters = reactive({ keyword: '', category: '', status: '' })
const categories = ref([])

const formVisible = ref(false)
const editing = ref(null)
const formRef = ref()
const form = reactive({
  title: '',
  summary: '',
  description: '',
  category: '',
  tagsInput: '',
  status: '迭代中',
  source: '独立创建'
})

const rules = { title: [{ required: true, message: '请输入项目名称', trigger: 'blur' }] }

const loadList = async () => {
  loading.value = true
  try {
    list.value = await projectApi.list({
      keyword: filters.keyword || undefined,
      category: filters.category || undefined,
      status: filters.status || undefined
    })
    categories.value = [...new Set(list.value.map(i => i.category).filter(Boolean))]
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filters.keyword = ''
  filters.category = ''
  filters.status = ''
  loadList()
}

const statusClass = (s) => ({
  '迭代中': 'pill--success',
  '已完结': 'pill--outline',
  '已归档': 'pill--brass'
}[s] || 'pill--outline')

const statusColor = (s) => ({
  '迭代中': 'var(--success)',
  '已完结': 'var(--indigo)',
  '已归档': 'var(--brass)'
}[s] || 'var(--line-strong)')

const formatDate = (str) => {
  if (!str) return '—'
  return new Date(str).toLocaleDateString('zh-CN')
}

const goDetail = (item) => {
  router.push(`/projects/${item.id}`)
}

const onAdd = () => {
  editing.value = null
  Object.assign(form, {
    title: '', summary: '', description: '', category: '',
    tagsInput: '', status: '迭代中', source: '独立创建'
  })
  formVisible.value = true
}

const onEdit = (row) => {
  editing.value = row
  Object.assign(form, {
    title: row.title,
    summary: row.summary || '',
    description: row.description || '',
    category: row.category || '',
    tagsInput: (row.tags || []).join(','),
    status: row.status,
    source: row.source || '独立创建'
  })
  formVisible.value = true
}

const onDelete = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除项目「${row.title}」？`, '提示', { type: 'warning' })
    await projectApi.remove(row.id)
    ElMessage.success('已删除')
    loadList()
  } catch (e) {}
}

const onSubmit = async () => {
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    const tags = form.tagsInput.split(/[,，]/).map(t => t.trim()).filter(Boolean)
    const payload = {
      title: form.title,
      summary: form.summary,
      description: form.description,
      category: form.category || null,
      tags,
      status: form.status,
      source: form.source
    }
    if (editing.value) {
      await projectApi.update(editing.value.id, payload)
      ElMessage.success('已更新')
    } else {
      await projectApi.create(payload)
      ElMessage.success('已创建')
    }
    formVisible.value = false
    loadList()
  })
}

onMounted(loadList)
</script>

<style scoped>
.project-source {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--ink-muted);
}

.project-source__label {
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--tint-neutral);
  font-size: 10.5px;
  letter-spacing: 0.06em;
}

.record-updated {
  margin: -2px 0 12px;
  font-size: 10.5px;
  letter-spacing: 0.04em;
  color: var(--ink-muted);
  font-variant-numeric: tabular-nums;
}
</style>
