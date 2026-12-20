<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Reference Library</p>
        <h1 class="page-title">
          参考项目
          <span class="page-title__count">{{ list.length }} 条</span>
        </h1>
        <p class="page-subtitle">收集论文、开源项目与优秀案例，按关注指数标记重要程度，作为选题与方案设计的参照</p>
      </div>
      <div class="page-actions">
        <el-button :icon="Upload" @click="importVisible = true">Excel 导入</el-button>
        <el-button :icon="MagicStick" @click="smartImportVisible = true">智能导入</el-button>
        <el-button type="primary" :icon="Plus" @click="onAdd">新增参考</el-button>
      </div>
    </div>

    <div class="toolbar">
      <el-input v-model="filters.keyword" placeholder="搜索项目名 / 描述" clearable style="width: 240px" @keyup.enter="loadList" />
      <el-select v-model="filters.category" placeholder="全部分类" clearable style="width: 160px">
        <el-option v-for="c in categories" :key="c" :label="c" :value="c" />
      </el-select>
      <el-select v-model="filters.is_used" placeholder="全部状态" clearable style="width: 140px">
        <el-option label="未采纳" :value="false" />
        <el-option label="已采纳" :value="true" />
      </el-select>
      <el-select v-model="filters.attention" placeholder="全部关注指数" clearable style="width: 160px" @change="loadList">
        <el-option label="3 星" :value="3" />
        <el-option label="2 星及以上" value="min2" />
        <el-option label="1 星及以上（已关注）" value="min1" />
        <el-option label="未关注" :value="0" />
      </el-select>
      <el-select v-model="filters.sort" style="width: 150px" @change="loadList">
        <el-option label="关注指数优先" value="attention" />
        <el-option label="最新优先" value="created" />
      </el-select>
      <el-button type="primary" @click="loadList">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>
    </div>

    <div class="table-card">
      <el-table :data="list" v-loading="loading">
        <el-table-column type="index" label="序号" width="58" align="center" />
        <el-table-column prop="title" label="项目名" min-width="190" show-overflow-tooltip>
          <template #default="{ row }">
            <div class="cell-stack">
              <span class="table-title">{{ row.title }}</span>
              <span v-if="row.category" class="cell-sub">分类 · {{ row.category }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="source" label="项目来源" min-width="160" show-overflow-tooltip />
        <el-table-column prop="source_date" label="时间" width="96" align="center">
          <template #default="{ row }">
            <span class="mono-num">{{ row.source_date || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="description" label="描述" min-width="160" show-overflow-tooltip />
        <el-table-column label="标签" min-width="160">
          <template #default="{ row }">
            <span v-for="t in (row.tags || []).slice(0, 3)" :key="t" class="chip" style="margin: 2px 4px 2px 0">{{ t }}</span>
            <span v-if="!(row.tags || []).length" class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="96">
          <template #default="{ row }">
            <span v-if="row.is_used" class="pill pill--success"><span class="pill__dot" />已采纳</span>
            <span v-else class="pill pill--outline">未采纳</span>
          </template>
        </el-table-column>
        <el-table-column label="关注指数" width="132" align="center">
          <template #default="{ row }">
            <span class="star-rating star-rating--clickable" :aria-label="`关注指数 ${row.attention_level ?? 0} 星`">
              <span
                v-for="n in 3"
                :key="n"
                class="star-rating__icon"
                :class="{ 'is-on': n <= (row.attention_level || 0) }"
                :title="n === (row.attention_level || 0) ? '点击取消关注' : `设为 ${n} 星`"
                @click="onSetAttention(row, n)"
              >★</span>
            </span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right" align="right">
          <template #default="{ row }">
            <el-button size="small" link type="primary" @click="onEdit(row)">编辑</el-button>
            <el-button
              size="small"
              link
              type="success"
              :disabled="row.is_used"
              @click="onPromote(row)"
            >提升为项目</el-button>
            <el-button size="small" link type="danger" @click="onDelete(row)">删除</el-button>
          </template>
        </el-table-column>

        <template #empty>
          <div class="empty-state">
            <div class="empty-state__mark"><el-icon><Collection /></el-icon></div>
            <p class="empty-state__title">{{ hasAttentionFilter ? '暂无符合关注指数的参考项目' : '还没有参考项目' }}</p>
            <p class="empty-state__desc">手动新增参考项目，或使用 Excel 批量导入已有资料。</p>
            <div class="empty-state__action" style="display: flex; gap: 10px">
              <el-button :icon="Upload" @click="importVisible = true">Excel 导入</el-button>
              <el-button :icon="MagicStick" @click="smartImportVisible = true">智能导入</el-button>
              <el-button type="primary" :icon="Plus" @click="onAdd">新增参考</el-button>
            </div>
          </div>
        </template>
      </el-table>
    </div>

    <el-dialog v-model="formVisible" :title="editing ? '编辑参考项目' : '新增参考项目'" width="600px">
      <el-form :model="form" :rules="rules" ref="formRef" label-width="88px">
        <el-form-item label="项目名" prop="title">
          <el-input v-model="form.title" placeholder="如：基于深度学习的缺陷检测方法" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="form.description" type="textarea" :rows="3" placeholder="核心思路、可借鉴之处" />
        </el-form-item>
        <el-form-item label="项目来源">
          <el-input v-model="form.source" placeholder="论文 / 网站 / 会议名 + 链接" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="时间">
              <el-input v-model="form.source_date" placeholder="如：2024-03、2024年" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="分类">
              <el-input v-model="form.category" placeholder="如：AI、Web" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="标签">
          <el-input v-model="form.tagsInput" placeholder="用逗号分隔，如：CV,检测,Transformer" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" @click="onSubmit">保 存</el-button>
      </template>
    </el-dialog>

    <!-- Excel 导入对话框 -->
    <el-dialog v-model="importVisible" title="Excel 批量导入参考项目" width="600px">
      <div class="import-hint">
        <span class="import-hint__label">表头要求</span>
        <span class="chip">序号</span>
        <span class="chip">项目名</span>
        <span class="chip">项目来源</span>
        <span class="chip">时间</span>
      </div>
      <el-upload
        ref="uploadRef"
        drag
        :auto-upload="false"
        :limit="1"
        accept=".xlsx,.xls"
        :on-change="onFileChange"
        :on-remove="onFileRemove"
      >
        <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
        <div class="el-upload__text">将 Excel 文件拖拽到此处，或<em>点击选择</em></div>
        <template #tip>
          <div class="el-upload__tip">支持 .xlsx / .xls 格式，第一行为表头</div>
        </template>
      </el-upload>
      <div v-if="previewRows.length" class="import-preview">
        <p class="import-preview__title">预览（前 {{ previewRows.length }} 行）</p>
        <el-table :data="previewRows" size="small" max-height="200">
          <el-table-column prop="seq" label="序号" width="60" />
          <el-table-column prop="title" label="项目名" min-width="120" />
          <el-table-column prop="source" label="项目来源" min-width="120" />
          <el-table-column prop="source_date" label="时间" width="80" />
        </el-table>
      </div>
      <template #footer>
        <el-button @click="importVisible = false">取消</el-button>
        <el-button
          type="primary"
          :loading="importing"
          :disabled="!selectedFile"
          @click="doExcelImport"
        >
          导 入
        </el-button>
      </template>
    </el-dialog>

    <!-- 智能导入：上传文件 / 粘贴网址，DeepSeek 结构化后预览确认 -->
    <SmartImportDialog v-model="smartImportVisible" default-target="reference" @imported="onSmartImported" />
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Upload, UploadFilled, Collection, MagicStick } from '@element-plus/icons-vue'
import { referenceProjectApi } from '@/api'
import request from '@/api/request'
import SmartImportDialog from '@/components/SmartImportDialog.vue'

const list = ref([])
const loading = ref(false)
const filters = reactive({
  keyword: '',
  category: '',
  is_used: undefined,
  attention: undefined,
  sort: 'attention'
})
const hasAttentionFilter = computed(() => filters.attention !== undefined && filters.attention !== '' && filters.attention !== null)
const categories = ref([])

const formVisible = ref(false)
const editing = ref(null)
const formRef = ref()
const form = reactive({ title: '', description: '', source: '', source_date: '', category: '', tagsInput: '' })
const rules = { title: [{ required: true, message: '请输入项目名', trigger: 'blur' }] }

const importVisible = ref(false)
const smartImportVisible = ref(false)
const importing = ref(false)
const selectedFile = ref(null)
const previewRows = ref([])
const uploadRef = ref(null)

const loadList = async () => {
  loading.value = true
  try {
    const params = {
      keyword: filters.keyword || undefined,
      category: filters.category || undefined,
      is_used: filters.is_used,
      sort: filters.sort
    }
    if (filters.attention === 0 || filters.attention === 3) {
      params.attention_level = filters.attention
    } else if (filters.attention === 'min2') {
      params.attention_min = 2
    } else if (filters.attention === 'min1') {
      params.attention_min = 1
    }
    list.value = await referenceProjectApi.list(params)
    categories.value = [...new Set(list.value.map(i => i.category).filter(Boolean))]
  } finally {
    loading.value = false
  }
}

const onSetAttention = async (row, star) => {
  const next = (row.attention_level || 0) === star ? 0 : star
  await referenceProjectApi.setAttention(row.id, next)
  ElMessage.success(next ? `已设为 ${next} 星关注` : '已取消关注')
  loadList()
}

const resetFilters = () => {
  filters.keyword = ''
  filters.category = ''
  filters.is_used = undefined
  filters.attention = undefined
  filters.sort = 'attention'
  loadList()
}

const resetForm = () => {
  Object.assign(form, { title: '', description: '', source: '', source_date: '', category: '', tagsInput: '' })
}

const onAdd = () => {
  editing.value = null
  resetForm()
  formVisible.value = true
}

const onEdit = (row) => {
  editing.value = row
  Object.assign(form, {
    title: row.title,
    description: row.description || '',
    source: row.source || '',
    source_date: row.source_date || '',
    category: row.category || '',
    tagsInput: (row.tags || []).join(',')
  })
  formVisible.value = true
}

const onSubmit = async () => {
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    const tags = form.tagsInput.split(/[,，]/).map(t => t.trim()).filter(Boolean)
    const payload = {
      title: form.title,
      description: form.description || null,
      source: form.source || null,
      source_date: form.source_date || null,
      category: form.category || null,
      tags
    }
    if (editing.value) {
      await referenceProjectApi.update(editing.value.id, payload)
      ElMessage.success('已更新')
    } else {
      await referenceProjectApi.create(payload)
      ElMessage.success('已创建')
    }
    formVisible.value = false
    loadList()
  })
}

const onDelete = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除参考项目「${row.title}」？`, '提示', { type: 'warning' })
    await referenceProjectApi.remove(row.id)
    ElMessage.success('已删除')
    loadList()
  } catch (e) {}
}

const onPromote = async (row) => {
  try {
    await ElMessageBox.confirm(
      `确认将「${row.title}」提升为建设项目？`,
      '提示',
      { type: 'info' }
    )
    await referenceProjectApi.promote(row.id, {})
    ElMessage.success('已提升，可在建设项目查看')
    loadList()
  } catch (e) {}
}

const onFileChange = (uploadFile) => {
  selectedFile.value = uploadFile.raw
  previewRows.value = []
  // 预览前 5 行
  const reader = new FileReader()
  reader.onload = (e) => {
    try {
      const XLSX = window.XLSX || null
      if (!XLSX) {
        // 不强制预览，至少显示文件名
        return
      }
      const data = new Uint8Array(e.target.result)
      const workbook = XLSX.read(data, { type: 'array' })
      const sheet = workbook.Sheets[workbook.SheetNames[0]]
      const rows = XLSX.utils.sheet_to_json(sheet, { header: 1 })
      if (rows.length > 1) {
        const headers = rows[0].map(h => String(h || '').trim())
        previewRows.value = rows.slice(1, 6).map((row, idx) => ({
          seq: row[headers.findIndex(h => h.includes('序号'))] || idx + 1,
          title: row[headers.findIndex(h => h.includes('项目名') || h === '标题' || h === 'title')] || '',
          source: row[headers.findIndex(h => h.includes('来源') || h === 'source')] || '',
          source_date: row[headers.findIndex(h => h.includes('时间') || h.includes('日期'))] || ''
        }))
      }
    } catch (err) {
      // 预览失败不影响上传
    }
  }
  reader.readAsArrayBuffer(uploadFile.raw)
}

const onFileRemove = () => {
  selectedFile.value = null
  previewRows.value = []
}

const doExcelImport = async () => {  if (!selectedFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }
  importing.value = true
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value)
    const result = await request.post('/reference-projects/import-excel', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    ElMessage.success(`成功导入 ${result.length} 项`)
    importVisible.value = false
    selectedFile.value = null
    previewRows.value = []
    uploadRef.value?.clearFiles()
    loadList()
  } catch (e) {
    // 错误由 request 拦截器处理
  } finally {
    importing.value = false
  }
}

const onSmartImported = (result) => {
  // 写入参考项目后刷新列表；写入建设项目时无需刷新本页
  if (result?.target === 'reference') {
    loadList()
  }
}

onMounted(loadList)
</script>

<style scoped>
.cell-stack {
  display: flex;
  flex-direction: column;
  gap: 2px;
  line-height: 1.45;
}

.cell-sub {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.star-rating--clickable .star-rating__icon {
  cursor: pointer;
  transition: color 0.15s, transform 0.15s;
}

.star-rating--clickable .star-rating__icon:hover {
  color: var(--brass);
  transform: scale(1.15);
}

.import-hint {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
  padding: 12px 14px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius);
  background: var(--el-fill-color-lighter);
}

.import-hint__label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--brass);
  margin-right: 4px;
}

.import-preview {
  margin-top: 16px;
}

.import-preview__title {
  margin-bottom: 8px;
  font-size: 12px;
  color: var(--ink-muted);
}
</style>
