<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Competitions</p>
        <h1 class="page-title">
          教师赛事
          <span class="page-title__count">{{ list.length }} 场</span>
        </h1>
        <p class="page-subtitle">赛事信息统一归档，按推荐指数与初赛时间排序</p>
      </div>
      <div class="page-actions">
        <el-button :icon="Upload" @click="openImport">批量导入</el-button>
        <el-button type="primary" :icon="Plus" @click="onAdd">新增比赛</el-button>
      </div>
    </div>

    <div class="toolbar">
      <el-input
        v-model="filters.keyword"
        placeholder="搜索比赛名称 / 主办方 / 地点"
        clearable
        style="width: 280px"
        @keyup.enter="loadList"
      />
      <el-select v-model="filters.level" placeholder="全部级别" clearable style="width: 140px">
        <el-option v-for="l in LEVELS" :key="l" :label="l" :value="l" />
      </el-select>
      <el-select v-model="filters.status" placeholder="全部状态" clearable style="width: 140px">
        <el-option v-for="s in COMPETITION_STATUSES" :key="s" :label="s" :value="s" />
      </el-select>
      <el-popover trigger="click" placement="bottom-start" :width="176">
        <template #reference>
          <el-button class="type-trigger">
            <el-icon style="margin-right: 5px"><Filter /></el-icon>
            类型{{ filters.type.length ? ` · ${filters.type.length}` : '' }}
          </el-button>
        </template>
        <div class="type-filter-popover">
          <el-checkbox
            v-for="t in TYPES"
            :key="t"
            v-model="filters.type"
            :label="t"
            :value="t"
            class="type-filter-item"
          />
          <div class="type-filter-actions">
            <el-button size="small" text @click="filters.type = TYPES.slice()">全选</el-button>
            <el-button size="small" text @click="filters.type = []">清除</el-button>
          </div>
        </div>
      </el-popover>
      <el-button type="primary" @click="loadList">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>

      <div class="toolbar__spacer" />

      <el-dropdown trigger="click" placement="bottom-end">
        <el-button>
          <el-icon style="margin-right: 5px"><Setting /></el-icon>列筛选
        </el-button>
        <template #dropdown>
          <el-dropdown-menu class="column-filter-menu">
            <el-dropdown-item
              v-for="col in columnOptions"
              :key="col.key"
              :class="{ 'is-checked': columnVisibility[col.key] }"
              @click="toggleColumn(col.key)"
            >
              <el-icon v-if="columnVisibility[col.key]" class="col-check"><Check /></el-icon>
              <span v-else class="col-check col-check--empty" />
              {{ col.label }}
            </el-dropdown-item>
            <el-dropdown-item divided>
              <div class="col-actions">
                <el-button size="small" @click.stop="showAllColumns">显示全部</el-button>
                <el-button size="small" @click.stop="hideAllColumns">隐藏全部</el-button>
              </div>
            </el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>

    <div class="table-card">
      <el-table :data="list" v-loading="loading" :row-style="{ cursor: 'default' }">
        <el-table-column type="index" label="序号" width="56" align="center" />
        <el-table-column v-if="columnVisibility.title" prop="title" label="比赛名称" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="table-title">{{ row.title }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="columnVisibility.session" prop="session" label="届次" width="160" show-overflow-tooltip />
        <el-table-column v-if="columnVisibility.organizer" prop="organizer" label="主办方" min-width="96" show-overflow-tooltip />
        <el-table-column v-if="columnVisibility.host" prop="host" label="承办方" min-width="140" show-overflow-tooltip />
        <el-table-column v-if="columnVisibility.work_name" prop="work_name" label="作品名称" min-width="140" show-overflow-tooltip />
        <el-table-column v-if="columnVisibility.participants" label="参与人员" min-width="160">
          <template #default="{ row }">
            <template v-if="splitParticipants(row.participants).length">
              <span
                v-for="name in splitParticipants(row.participants)"
                :key="name"
                class="chip"
                style="margin: 2px 4px 2px 0"
              >{{ name }}</span>
            </template>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column v-if="columnVisibility.type" label="类型" min-width="96">
          <template #default="{ row }">
            <template v-if="Array.isArray(row.type) && row.type.length">
              <span v-for="t in row.type" :key="t" class="chip" style="margin: 2px 4px 2px 0">{{ t }}</span>
            </template>
            <span v-else-if="row.type" class="text-muted">{{ row.type }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column
          v-if="columnVisibility.weight"
          prop="weight"
          label="推荐指数"
          width="118"
          align="center"
          sortable
        >
          <template #default="{ row }">
            <span class="star-rating" :aria-label="`推荐指数 ${row.weight ?? 0} 星`">
              <span
                v-for="n in 5"
                :key="n"
                class="star-rating__icon"
                :class="{ 'is-on': n <= (row.weight || 0) }"
              >★</span>
            </span>
          </template>
        </el-table-column>
        <el-table-column v-if="columnVisibility.level" label="级别" width="88">
          <template #default="{ row }">
            <span v-if="row.level" class="pill pill--outline">{{ row.level }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="columnVisibility.is_independent_track" label="独立赛道" width="90" align="center">
          <template #default="{ row }">
            <span v-if="row.is_independent_track" class="pill pill--brass">是</span>
            <span v-else class="text-muted">否</span>
          </template>
        </el-table-column>
        <el-table-column v-if="columnVisibility.registration_deadline" label="报名截止" width="122" align="center">
          <template #default="{ row }">
            <span class="mono-num">{{ row.registration_deadline || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="columnVisibility.preliminary_date" label="初赛时间" width="122" align="center">
          <template #default="{ row }">
            <span class="mono-num">{{ row.preliminary_date || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="columnVisibility.final_date" label="决赛时间" width="122" align="center">
          <template #default="{ row }">
            <span class="mono-num">{{ row.final_date || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column v-if="columnVisibility.location" prop="location" label="地点" min-width="110" show-overflow-tooltip />
        <el-table-column v-if="columnVisibility.status" label="状态" width="96" align="center">
          <template #default="{ row }">
            <span v-if="row.status" class="pill" :class="statusClass(row.status)">
              <span class="pill__dot" />{{ row.status }}
            </span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="132" fixed="right" align="right">
          <template #default="{ row }">
            <el-button size="small" link type="primary" @click="onEdit(row)">编辑</el-button>
            <el-button size="small" link type="primary" @click="onParticipate(row)">参与</el-button>
            <el-button size="small" link type="danger" @click="onDelete(row)">删除</el-button>
          </template>
        </el-table-column>

        <template #empty>
          <div class="empty-state">
            <div class="empty-state__mark"><el-icon><Trophy /></el-icon></div>
            <p class="empty-state__title">还没有比赛记录</p>
            <p class="empty-state__desc">把比赛信息归档到这里，后续的参赛、指导与项目复用都会更方便。</p>
            <el-button type="primary" :icon="Plus" class="empty-state__action" @click="onAdd">
              新增第一场比赛
            </el-button>
          </div>
        </template>
      </el-table>
    </div>

    <CompetitionForm v-model:visible="formVisible" :record="formRecord" @saved="loadList" />
    <ParticipateDialog
      v-model:visible="participateVisible"
      :competition="participateCompetition"
      @saved="loadList"
    />

    <el-dialog v-model="importVisible" title="批量导入教师赛事" width="720px" :close-on-click-modal="false">
      <div class="import-hint">
        <span class="import-hint__label">表头要求</span>
        <span v-for="h in importHeaders" :key="h" class="chip">{{ h }}</span>
        <el-button link type="primary" :icon="Download" @click="downloadTemplate">下载模板</el-button>
      </div>
      <el-upload
        ref="uploadRef"
        drag
        :auto-upload="false"
        :limit="1"
        accept=".xlsx,.csv"
        :on-change="onFileChange"
        :on-remove="onFileRemove"
      >
        <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
        <div class="el-upload__text">将 Excel / CSV 文件拖拽到此处，或<em>点击选择</em></div>
        <template #tip>
          <div class="el-upload__tip">
            支持 .xlsx / .csv，第一行为表头；比赛名称必填，类型多个用顿号分隔，可部分成功
          </div>
        </template>
      </el-upload>
      <div v-if="importResult" class="import-result">
        <div class="import-result__summary">
          <span class="pill pill--success">成功 {{ importResult.success_count }} 条</span>
          <span class="pill" :class="importResult.failure_count ? 'pill--warning' : 'pill--outline'">
            失败 {{ importResult.failure_count }} 条
          </span>
          <span class="import-result__total">共处理 {{ importResult.total }} 行</span>
        </div>
        <el-table
          v-if="importResult.failures.length"
          :data="importResult.failures"
          size="small"
          max-height="240"
          border
        >
          <el-table-column prop="row" label="行号" width="80" align="center" />
          <el-table-column label="比赛名称" min-width="180">
            <template #default="{ row }">
              <span v-if="row.title">{{ row.title }}</span>
              <span v-else class="text-muted">—</span>
            </template>
          </el-table-column>
          <el-table-column prop="reason" label="失败原因" min-width="240" />
        </el-table>
      </div>
      <template #footer>
        <el-button @click="importVisible = false">关闭</el-button>
        <el-button type="primary" :loading="importing" :disabled="!selectedFile" @click="doImport">
          导 入
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Setting, Check, Filter, Trophy, Upload, UploadFilled, Download } from '@element-plus/icons-vue'
import { competitionApi } from '@/api'
import { COMPETITION_STATUSES, competitionStatusClass as statusClass } from '@/constants/competitionStatus'
import CompetitionForm from './CompetitionForm.vue'
import ParticipateDialog from './ParticipateDialog.vue'

const LEVELS = ['国际级', '国家级', '省级', '校级', '其他']
const TYPES = ['CTF', '对抗赛', '实践赛', '作品赛', '项目', '其他']

// 参与人员以「、」等分隔存储，列表按姓名拆成标签展示
const splitParticipants = (text) => (text || '')
  .split(/[,，、;；]+/)
  .map((name) => name.trim())
  .filter(Boolean)

const list = ref([])
const loading = ref(false)
const filters = reactive({ keyword: '', type: [], level: '', status: '' })
const formVisible = ref(false)
const formRecord = ref(null)
const participateVisible = ref(false)
const participateCompetition = ref(null)
const importVisible = ref(false)
const importing = ref(false)
const selectedFile = ref(null)
const importResult = ref(null)
const uploadRef = ref(null)
const importHeaders = ['比赛名称', '主办方', '级别', '类型', '状态', '初赛时间', '决赛时间', '报名截止', '推荐指数']

// 列显隐控制
const columnOptions = [
  { key: 'title', label: '比赛名称' },
  { key: 'session', label: '届次' },
  { key: 'organizer', label: '主办方' },
  { key: 'host', label: '承办方' },
  { key: 'work_name', label: '作品名称' },
  { key: 'participants', label: '参与人员' },
  { key: 'type', label: '类型' },
  { key: 'level', label: '级别' },
  { key: 'weight', label: '推荐指数' },
  { key: 'is_independent_track', label: '独立赛道' },
  { key: 'registration_deadline', label: '报名截止' },
  { key: 'preliminary_date', label: '初赛时间' },
  { key: 'final_date', label: '决赛时间' },
  { key: 'location', label: '地点' },
  { key: 'status', label: '状态' }
]

const defaultHidden = ['session', 'host', 'work_name', 'participants', 'is_independent_track', 'location']
const columnVisibility = reactive(
  Object.fromEntries(columnOptions.map(c => [c.key, !defaultHidden.includes(c.key)]))
)

const toggleColumn = (key) => {
  columnVisibility[key] = !columnVisibility[key]
}

const showAllColumns = () => {
  columnOptions.forEach(c => { columnVisibility[c.key] = true })
}

const hideAllColumns = () => {
  columnOptions.forEach(c => { columnVisibility[c.key] = false })
}

const loadList = async () => {
  loading.value = true
  try {
    list.value = await competitionApi.list({
      keyword: filters.keyword || undefined,
      type: filters.type || undefined,
      level: filters.level || undefined,
      status: filters.status || undefined,
      audience: 'teacher'
    })
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filters.keyword = ''
  filters.type = []
  filters.level = ''
  filters.status = ''
  loadList()
}

const onAdd = () => {
  formRecord.value = null
  formVisible.value = true
}

const onEdit = (row) => {
  formRecord.value = { ...row }
  formVisible.value = true
}

const onDelete = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除比赛「${row.title}」？`, '提示', { type: 'warning' })
    await competitionApi.remove(row.id)
    ElMessage.success('已删除')
    loadList()
  } catch (e) {}
}

const onParticipate = (row) => {
  participateCompetition.value = row
  participateVisible.value = true
}

const openImport = () => {
  selectedFile.value = null
  importResult.value = null
  uploadRef.value?.clearFiles()
  importVisible.value = true
}

const onFileChange = (uploadFile) => {
  selectedFile.value = uploadFile.raw
  importResult.value = null
}

const onFileRemove = () => {
  selectedFile.value = null
  importResult.value = null
}

const downloadTemplate = async () => {
  try {
    const blob = await competitionApi.importTemplate()
    const url = window.URL.createObjectURL(new Blob([blob]))
    const link = document.createElement('a')
    link.href = url
    link.download = '教师赛事导入模板.xlsx'
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(url)
  } catch (e) {
    // 错误提示由请求拦截器处理
  }
}

const doImport = async () => {
  if (!selectedFile.value) {
    ElMessage.warning('请先选择文件')
    return
  }
  importing.value = true
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value)
    const result = await competitionApi.importCompetitions(formData)
    importResult.value = result
    if (result.success_count) {
      ElMessage.success(`导入完成：成功 ${result.success_count} 条，失败 ${result.failure_count} 条`)
    } else {
      ElMessage.warning(`导入完成：成功 0 条，失败 ${result.failure_count} 条`)
    }
    if (result.success_count) {
      loadList()
    }
  } catch (e) {
    // 错误提示由请求拦截器处理
  } finally {
    importing.value = false
  }
}

onMounted(loadList)
</script>

<style scoped>
.type-filter-popover {
  display: flex;
  flex-direction: column;
}

.type-filter-item {
  height: 30px;
}

.type-filter-actions {
  display: flex;
  justify-content: space-between;
  padding-top: 8px;
  margin-top: 6px;
  border-top: 1px solid var(--line);
}

.column-filter-menu {
  max-height: 420px;
  overflow-y: auto;
}

.col-check {
  width: 16px;
  color: var(--indigo);
  display: inline-flex;
}

.col-check--empty {
  display: inline-block;
}

.col-actions {
  display: flex;
  gap: 6px;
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

.import-result {
  margin-top: 16px;
}

.import-result__summary {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.import-result__total {
  font-size: 12px;
  color: var(--ink-muted);
}

@media (max-width: 640px) {
  .type-trigger {
    width: 100%;
  }
}
</style>

<style>
/* 列筛选菜单样式（非 scoped 才能覆盖 el-dropdown-menu） */
.column-filter-menu .el-dropdown-menu__item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding-right: 24px;
}
.column-filter-menu .el-dropdown-menu__item.is-checked {
  font-weight: 600;
  color: var(--ink);
}
</style>
