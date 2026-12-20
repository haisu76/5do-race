<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Student Archive</p>
        <h1 class="page-title">
          学生档案
          <span class="page-title__count">{{ list.length }} 人</span>
        </h1>
        <p class="page-subtitle">维护学生名册；参与比赛按姓名从学生赛事记录自动汇总，只读展示</p>
      </div>
      <div class="page-actions">
        <el-button :icon="Upload" @click="openImport">批量导入</el-button>
        <el-button type="primary" :icon="Plus" @click="onAdd">新增学生</el-button>
      </div>
    </div>

    <div class="dist-grid">
      <section class="panel">
        <div class="panel__head">
          <h2 class="panel__title">年级分布</h2>
          <span class="panel__hint">按当前筛选 · {{ list.length }} 人</span>
        </div>
        <div class="panel__body dist-body">
          <div v-for="item in gradeDistribution" :key="item.label" class="dist-row">
            <span class="dist-row__label">{{ item.label }}</span>
            <span class="dist-row__bar">
              <span class="dist-row__fill" :style="{ width: item.percent + '%' }" />
            </span>
            <span class="dist-row__count">{{ item.count }} 人</span>
            <span class="dist-row__percent">{{ item.percent }}%</span>
          </div>
          <p v-if="!gradeDistribution.length" class="dist-empty">暂无数据</p>
        </div>
      </section>

      <section class="panel">
        <div class="panel__head">
          <h2 class="panel__title">性别分布</h2>
          <span class="panel__hint">按当前筛选 · {{ list.length }} 人</span>
        </div>
        <div class="panel__body dist-body">
          <div v-for="item in genderDistribution" :key="item.label" class="dist-row">
            <span class="dist-row__label">{{ item.label }}</span>
            <span class="dist-row__bar">
              <span class="dist-row__fill" :style="{ width: item.percent + '%' }" />
            </span>
            <span class="dist-row__count">{{ item.count }} 人</span>
            <span class="dist-row__percent">{{ item.percent }}%</span>
          </div>
          <p v-if="!genderDistribution.length" class="dist-empty">暂无数据</p>
        </div>
      </section>
    </div>

    <div class="toolbar">
      <el-input
        v-model="filters.keyword"
        placeholder="搜索姓名 / 专业 / 特长"
        clearable
        style="width: 240px"
        @keyup.enter="loadList"
      />
      <el-select v-model="filters.gender" placeholder="全部性别" clearable style="width: 120px">
        <el-option label="男" value="男" />
        <el-option label="女" value="女" />
      </el-select>
      <el-input v-model="filters.grade" placeholder="年级" clearable style="width: 130px" @keyup.enter="loadList" />
      <el-select v-model="filters.enrollment_status" placeholder="全部状态" clearable style="width: 130px">
        <el-option label="在校" value="在校" />
        <el-option label="已毕业" value="已毕业" />
      </el-select>
      <el-select
        v-if="userStore.isAdmin"
        v-model="filters.teacher_id"
        placeholder="全部教师"
        clearable
        filterable
        style="width: 160px"
      >
        <el-option v-for="t in teachers" :key="t.id" :label="t.name" :value="t.id" />
      </el-select>
      <el-button type="primary" @click="loadList">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>
    </div>

    <div class="table-card">
      <el-table :data="list" v-loading="loading" row-key="id">
        <el-table-column type="expand">
          <template #default="{ row }">
            <div class="roster-expand">
              <div class="roster-expand__head">
                <span class="roster-expand__title">
                  参与比赛 · {{ row.competitions.length }} 项
                </span>
                <span class="roster-expand__hint">按姓名从学生赛事记录自动汇总，此处只读</span>
              </div>
              <el-table v-if="row.competitions.length" :data="row.competitions" size="small" border>
                <el-table-column prop="competition_title" label="比赛名称" min-width="220" show-overflow-tooltip />
                <el-table-column label="赛道" width="150" show-overflow-tooltip>
                  <template #default="{ row: c }">
                    <span v-if="c.track_name">{{ c.track_name }}</span>
                    <span v-else class="text-muted">—</span>
                  </template>
                </el-table-column>
                <el-table-column label="最终成绩" width="170">
                  <template #default="{ row: c }">
                    <span v-if="c.final_result">{{ c.final_result }}</span>
                    <span v-else-if="c.preliminary_result" class="text-muted">预赛 {{ c.preliminary_result }}</span>
                    <span v-else class="text-muted">—</span>
                  </template>
                </el-table-column>
                <el-table-column label="状态" width="120" align="center">
                  <template #default="{ row: c }">
                    <span v-if="c.status" class="pill" :class="statusClass(c.status)">
                      <span class="pill__dot" />{{ c.status }}
                    </span>
                    <span v-else class="text-muted">—</span>
                  </template>
                </el-table-column>
              </el-table>
              <p v-else class="text-muted roster-expand__empty">暂无参赛记录</p>
            </div>
          </template>
        </el-table-column>
        <el-table-column type="index" label="序号" width="64" align="center" :index="(i) => i + 1" />
        <el-table-column label="姓名" width="110">
          <template #default="{ row }">
            <span class="table-title">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column label="性别" width="80" align="center">
          <template #default="{ row }">
            <span v-if="row.gender">{{ row.gender }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="年级" width="110">
          <template #default="{ row }">
            <span v-if="row.grade">{{ row.grade }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="在校状态" width="110" align="center">
          <template #default="{ row }">
            <span
              class="pill"
              :class="row.enrollment_status === '已毕业' ? 'pill--outline' : 'pill--success'"
            >
              <span class="pill__dot" />{{ row.enrollment_status || '在校' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="专业" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.major">{{ row.major }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="特长" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.specialty">{{ row.specialty }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="参与比赛" width="118" align="center">
          <template #default="{ row }">
            <span class="pill pill--indigo">{{ row.competitions.length }} 项</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="112" fixed="right" align="right">
          <template #default="{ row }">
            <el-button size="small" link type="primary" @click="onEdit(row)">编辑</el-button>
            <el-button size="small" link type="danger" @click="onDelete(row)">删除</el-button>
          </template>
        </el-table-column>

        <template #empty>
          <div class="empty-state">
            <div class="empty-state__mark"><el-icon><UserFilled /></el-icon></div>
            <p class="empty-state__title">暂无学生档案</p>
            <p class="empty-state__desc">先登记学生的基础信息，参与比赛会按姓名自动汇总。</p>
            <el-button type="primary" :icon="Plus" class="empty-state__action" @click="onAdd">
              新增学生
            </el-button>
          </div>
        </template>
      </el-table>
    </div>

    <el-dialog
      v-model="formVisible"
      :title="editing ? '编辑学生档案' : '新增学生档案'"
      width="620px"
      :close-on-click-modal="false"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="92px">
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="姓名" prop="name">
              <el-input v-model="form.name" placeholder="学生姓名" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="性别">
              <el-select v-model="form.gender" placeholder="请选择" clearable style="width: 100%">
                <el-option label="男" value="男" />
                <el-option label="女" value="女" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="年级">
              <el-input v-model="form.grade" placeholder="如：2023级 / 大二" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="专业">
              <el-input v-model="form.major" placeholder="如：计算机科学与技术" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="在校状态">
              <el-select v-model="form.enrollment_status" style="width: 100%">
                <el-option label="在校" value="在校" />
                <el-option label="已毕业" value="已毕业" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item v-if="userStore.isAdmin" label="归属教师">
          <el-select v-model="form.teacher_id" placeholder="默认为自己" clearable filterable style="width: 100%">
            <el-option v-for="t in teachers" :key="t.id" :label="t.name" :value="t.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="特长">
          <el-input v-model="form.specialty" type="textarea" :rows="2" placeholder="如：算法设计、前端开发、演讲表达" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSubmit">保 存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="importVisible" title="批量导入学生" width="700px" :close-on-click-modal="false">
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
            支持 .xlsx / .csv，第一行为表头；姓名必填，同教师下重名会提示，可部分成功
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
          <el-table-column label="姓名" width="120">
            <template #default="{ row }">
              <span v-if="row.name">{{ row.name }}</span>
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
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, UserFilled, Upload, UploadFilled, Download } from '@element-plus/icons-vue'
import { studentApi, userApi } from '@/api'
import { competitionStatusClass as statusClass } from '@/constants/competitionStatus'
import { useUserStore } from '@/store/user'

const userStore = useUserStore()
const list = ref([])
const teachers = ref([])
const loading = ref(false)
const formVisible = ref(false)
const editing = ref(null)
const formRef = ref()
const saving = ref(false)

// 批量导入
const importVisible = ref(false)
const uploadRef = ref()
const selectedFile = ref(null)
const importing = ref(false)
const importResult = ref(null)
const importHeaders = ['姓名', '性别', '年级', '专业', '特长', '在校状态']

const filters = reactive({
  keyword: '',
  gender: '',
  grade: '',
  enrollment_status: '',
  teacher_id: null
})

const form = reactive({
  name: '',
  gender: '',
  grade: '',
  major: '',
  specialty: '',
  enrollment_status: '在校',
  teacher_id: null
})

const rules = {
  name: [{ required: true, message: '请输入学生姓名', trigger: 'blur' }]
}

// 统计分布：随当前列表（已应用筛选）在前端计算
const buildDistribution = (field, compare) => {
  const counts = new Map()
  list.value.forEach((row) => {
    const raw = (row[field] || '').trim()
    const key = raw || '未填写'
    counts.set(key, (counts.get(key) || 0) + 1)
  })
  const total = list.value.length
  if (!total) return []
  return [...counts.entries()]
    .map(([label, count]) => ({
      label,
      count,
      percent: Number(((count / total) * 100).toFixed(1))
    }))
    .sort(compare)
}

const gradeDistribution = computed(() =>
  buildDistribution('grade', (a, b) => {
    if (a.label === '未填写') return 1
    if (b.label === '未填写') return -1
    return a.label.localeCompare(b.label, 'zh-CN', { numeric: true })
  })
)

const genderOrder = { 男: 0, 女: 1 }
const genderDistribution = computed(() =>
  buildDistribution('gender', (a, b) => {
    const oa = genderOrder[a.label] ?? 9
    const ob = genderOrder[b.label] ?? 9
    return oa - ob || b.count - a.count
  })
)

const loadList = async () => {
  loading.value = true
  try {
    list.value = await studentApi.list({
      keyword: filters.keyword || undefined,
      gender: filters.gender || undefined,
      grade: filters.grade || undefined,
      enrollment_status: filters.enrollment_status || undefined,
      teacher_id: filters.teacher_id || undefined
    })
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filters.keyword = ''
  filters.gender = ''
  filters.grade = ''
  filters.enrollment_status = ''
  filters.teacher_id = null
  loadList()
}

const loadTeachers = async () => {
  try {
    teachers.value = await userApi.list({ role: 'teacher' })
  } catch (e) {}
}

const resetForm = () => {
  Object.assign(form, {
    name: '',
    gender: '',
    grade: '',
    major: '',
    specialty: '',
    enrollment_status: '在校',
    teacher_id: null
  })
}

const onAdd = () => {
  editing.value = null
  resetForm()
  formVisible.value = true
}

const onEdit = (row) => {
  editing.value = row
  Object.assign(form, {
    name: row.name,
    gender: row.gender || '',
    grade: row.grade || '',
    major: row.major || '',
    specialty: row.specialty || '',
    enrollment_status: row.enrollment_status || '在校',
    teacher_id: row.teacher_id
  })
  formVisible.value = true
}

const onSubmit = async () => {
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    saving.value = true
    try {
      const payload = {
        name: form.name.trim(),
        gender: form.gender || null,
        grade: form.grade || null,
        major: form.major || null,
        specialty: form.specialty || null,
        enrollment_status: form.enrollment_status || '在校'
      }
      if (userStore.isAdmin) {
        payload.teacher_id = form.teacher_id || null
      }
      if (editing.value) {
        await studentApi.update(editing.value.id, payload)
        ElMessage.success('已更新')
      } else {
        await studentApi.create(payload)
        ElMessage.success('已创建')
      }
      formVisible.value = false
      loadList()
    } catch (e) {
      // 错误提示由请求拦截器处理
    } finally {
      saving.value = false
    }
  })
}

const onDelete = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除学生「${row.name}」的档案？`, '提示', { type: 'warning' })
    await studentApi.remove(row.id)
    ElMessage.success('已删除')
    loadList()
  } catch (e) {}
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
    const blob = await studentApi.importTemplate()
    const url = window.URL.createObjectURL(new Blob([blob]))
    const link = document.createElement('a')
    link.href = url
    link.download = '学生导入模板.xlsx'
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
    const result = await studentApi.importStudents(formData)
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

onMounted(() => {
  loadList()
  if (userStore.isAdmin) {
    loadTeachers()
  }
})
</script>

<style scoped>
.dist-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 18px;
}

.dist-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 88px;
}

.dist-row {
  display: grid;
  grid-template-columns: minmax(64px, 96px) minmax(0, 1fr) 52px 52px;
  align-items: center;
  gap: 10px;
}

.dist-row__label {
  font-size: 12.5px;
  color: var(--ink-soft);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.dist-row__bar {
  position: relative;
  height: 6px;
  border-radius: 3px;
  background: var(--tint-neutral);
  overflow: hidden;
}

.dist-row__fill {
  display: block;
  height: 100%;
  border-radius: 3px;
  background: linear-gradient(90deg, var(--indigo), var(--indigo-soft, var(--indigo)));
  transition: width 0.3s ease;
}

.dist-row__count,
.dist-row__percent {
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
  text-align: right;
}

.dist-row__count {
  color: var(--ink);
}

.dist-row__percent {
  color: var(--ink-muted);
}

.dist-empty {
  margin: 0;
  font-size: 12.5px;
  color: var(--ink-muted);
}

.roster-expand {
  padding: 12px 16px 14px 48px;
  background: var(--el-fill-color-lighter);
}

.roster-expand__head {
  display: flex;
  align-items: baseline;
  gap: 10px;
  margin-bottom: 10px;
}

.roster-expand__title {
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}

.roster-expand__hint {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.roster-expand__empty {
  margin: 0;
  font-size: 12.5px;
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

@media (max-width: 960px) {
  .dist-grid {
    grid-template-columns: 1fr;
  }
}
</style>
