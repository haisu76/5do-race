<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Student Competitions</p>
        <h1 class="page-title">
          学生赛事
          <span class="page-title__count">{{ list.length }} 项</span>
        </h1>
        <p class="page-subtitle">记录您指导的学生队伍、成员名单与赛事结果</p>
      </div>
      <div class="page-actions">
        <el-button :icon="Upload" @click="openImport">批量导入</el-button>
        <el-button type="primary" :icon="Plus" @click="onAdd">新增学生赛事</el-button>
      </div>
    </div>

    <div class="toolbar">
      <el-input
        v-model="keyword"
        placeholder="搜索比赛名称 / 指导教师 / 队伍名称"
        clearable
        style="width: 320px"
        @keyup.enter="loadList"
      />
      <el-select v-model="statusFilter" placeholder="全部状态" clearable style="width: 140px">
        <el-option v-for="s in COMPETITION_STATUSES" :key="s" :label="s" :value="s" />
      </el-select>
      <el-button type="primary" @click="loadList">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>
    </div>

    <div class="table-card">
      <el-table :data="list" v-loading="loading">
        <el-table-column type="index" label="序号" width="58" align="center" />
        <el-table-column label="比赛名称" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">
            <div class="cell-stack">
              <span class="table-title">{{ row.competition_title }}</span>
              <span class="cell-sub">
                {{ row.competition_organizer || '主办方待补充' }}
                <template v-if="row.competition_level"> · {{ row.competition_level }}</template>
              </span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="类型" width="104">
          <template #default="{ row }">
            <template v-if="Array.isArray(row.competition_type) && row.competition_type.length">
              <span v-for="t in row.competition_type.slice(0, 2)" :key="t" class="chip" style="margin: 2px 4px 2px 0">{{ t }}</span>
            </template>
            <span v-else-if="row.competition_type" class="text-muted">{{ row.competition_type }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="推荐指数" width="112" align="center">
          <template #default="{ row }">
            <span class="star-rating" :aria-label="`推荐指数 ${row.competition_weight ?? 0} 星`">
              <span
                v-for="n in 5"
                :key="n"
                class="star-rating__icon"
                :class="{ 'is-on': n <= (row.competition_weight || 0) }"
              >★</span>
            </span>
          </template>
        </el-table-column>
        <el-table-column label="赛程" width="128">
          <template #default="{ row }">
            <div class="cell-stack sched">
              <span><em>初赛</em>{{ row.competition_preliminary_date || '—' }}</span>
              <span><em>决赛</em>{{ row.competition_final_date || '—' }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="赛道" width="120" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.track_name">{{ row.track_name }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="最终成绩" width="132">
          <template #default="{ row }">
            <div class="cell-stack sched">
              <span><em>预赛</em>{{ row.preliminary_result || '—' }}</span>
              <span><em>决赛</em>{{ row.final_result || '—' }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="奖项设置" width="170">
          <template #default="{ row }">
            <span
              v-if="row.competition_award_setup"
              class="award-summary"
              :title="row.competition_award_setup"
            >{{ awardSummary(row.competition_award_setup) }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="队伍 / 指导" min-width="140">
          <template #default="{ row }">
            <div class="cell-stack">
              <span class="table-title">{{ row.team_name || '—' }}</span>
              <span class="cell-sub">指导教师 · {{ row.teacher_name || '—' }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="学生名单" min-width="180">
          <template #default="{ row }">
            <span v-for="m in row.members" :key="m.id" class="student-chip">
              {{ m.name }}
              <span v-if="m.role === '队长'" class="student-chip__star">★</span>
              <span v-if="m.student_no" class="student-chip__no">{{ m.student_no }}</span>
            </span>
            <span v-if="!row.members?.length" class="text-muted">—</span>
            <span v-else class="member-count">共 {{ row.student_count || row.members.length }} 人</span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="104" align="center">
          <template #default="{ row }">
            <span v-if="row.status" class="pill" :class="statusClass(row.status)">
              <span class="pill__dot" />{{ row.status }}
            </span>
            <span v-else class="text-muted">—</span>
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
            <p class="empty-state__title">还没有学生赛事记录</p>
            <p class="empty-state__desc">新增一条指导记录，登记队伍、学生成员与比赛结果。</p>
            <el-button type="primary" :icon="Plus" class="empty-state__action" @click="onAdd">
              新增学生赛事
            </el-button>
          </div>
        </template>
      </el-table>
    </div>

    <!-- 编辑对话框 -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEdit ? '编辑学生赛事' : '新增学生赛事'"
      width="720px"
      :close-on-click-modal="false"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="92px">
        <div class="form-section">
          <h3 class="form-section__title">赛事与指导信息</h3>
          <el-row :gutter="16">
            <el-col :xs="24" :sm="12">
              <el-form-item label="比赛" prop="competition_id">
                <el-select v-model="form.competition_id" filterable placeholder="请选择比赛" style="width: 100%" @change="onCompetitionChange">
                  <el-option v-for="c in competitions" :key="c.id" :label="c.title" :value="c.id" />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12">
              <el-form-item label="指导教师" prop="teacher_id">
                <el-select v-model="form.teacher_id" filterable placeholder="请选择指导教师" style="width: 100%" @change="onTeacherChange">
                  <el-option v-for="t in teachers" :key="t.id" :label="t.name" :value="t.id" />
                </el-select>
              </el-form-item>
            </el-col>
          </el-row>

          <div v-if="selectedComp" class="comp-detail-card">
            <div class="comp-detail-card__item"><span>主办方</span>{{ selectedComp.organizer || '—' }}</div>
            <div class="comp-detail-card__item"><span>级别</span>{{ selectedComp.level || '—' }}</div>
            <div class="comp-detail-card__item"><span>类型</span>{{ selectedComp.type || '—' }}</div>
            <div class="comp-detail-card__item">
              <span>推荐指数</span>
              <span class="star-rating" :aria-label="`推荐指数 ${selectedComp.weight ?? 0} 星`">
                <span
                  v-for="n in 5"
                  :key="n"
                  class="star-rating__icon"
                  :class="{ 'is-on': n <= (selectedComp.weight || 0) }"
                >★</span>
              </span>
            </div>
            <div class="comp-detail-card__item"><span>初赛</span>{{ selectedComp.preliminary_date || '—' }}</div>
            <div class="comp-detail-card__item"><span>决赛</span>{{ selectedComp.final_date || '—' }}</div>
            <div v-if="selectedComp.preliminary_format" class="comp-detail-card__item comp-detail-card__item--wide">
              <span>初赛形式</span>{{ selectedComp.preliminary_format }}
            </div>
            <div v-if="selectedComp.final_format" class="comp-detail-card__item comp-detail-card__item--wide">
              <span>决赛形式</span>{{ selectedComp.final_format }}
            </div>
          </div>

          <el-form-item label="奖项设置">
            <el-input
              v-model="awardSetup"
              type="textarea"
              :rows="3"
              resize="vertical"
              :disabled="!form.competition_id"
              placeholder="该比赛设置的奖项、名额、奖金或证书规则，可留空"
            />
            <div class="award-scope-tip">
              <el-icon><InfoFilled /></el-icon>
              <span>该内容属于这场比赛，修改会影响该比赛下的所有记录</span>
            </div>
          </el-form-item>

          <el-form-item label="最终成绩">
            <div class="result-grid">
              <el-input v-model="form.preliminary_result" placeholder="预赛成绩，如：第 3 名 / 85 分">
                <template #prepend>预赛</template>
              </el-input>
              <el-input v-model="form.final_result" placeholder="决赛成绩，如：一等奖 / 92 分">
                <template #prepend>决赛</template>
              </el-input>
            </div>
          </el-form-item>

          <el-row :gutter="16">
            <el-col :xs="24" :sm="12">
              <el-form-item label="队伍名称" prop="team_name">
                <el-input v-model="form.team_name" placeholder="如：创新先锋队" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12">
              <el-form-item label="赛道名称">
                <el-input v-model="form.track_name" placeholder="如：人工智能赛道" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="12">
              <el-form-item label="状态">
                <el-select v-model="form.status" placeholder="请选择" clearable style="width: 100%">
                  <el-option v-for="s in COMPETITION_STATUSES" :key="s" :label="s" :value="s" />
                </el-select>
              </el-form-item>
            </el-col>
          </el-row>
        </div>

        <div class="form-section">
          <h3 class="form-section__title">学生成员</h3>
          <el-form-item label="档案选择">
            <el-select
              v-model="archiveIds"
              multiple
              filterable
              :loading="studentsLoading"
              :disabled="!form.teacher_id"
              placeholder="从学生档案多选，可搜索姓名 / 专业"
              style="width: 100%"
              @change="onArchiveChange"
            >
              <el-option v-for="s in students" :key="s.id" :label="s.name" :value="s.id">
                <span>{{ s.name }}</span>
                <span
                  v-if="s.grade || s.major"
                  style="float: right; margin-left: 16px; font-size: 12px; color: var(--ink-muted)"
                >{{ [s.grade, s.major].filter(Boolean).join(' · ') }}</span>
              </el-option>
            </el-select>
            <div class="field-tip">选中档案学生后自动带出姓名与年级专业；档案未录入的成员请用下方「手工添加成员」</div>
          </el-form-item>
          <div class="member-list">
            <div v-for="(m, idx) in form.members" :key="m.student_id ? `archive-${m.student_id}` : `manual-${idx}`" class="member-row">
              <template v-if="m.student_id">
                <el-tag size="small" effect="plain" class="member-row__name">{{ m.name }}</el-tag>
                <span class="member-row__meta">{{ [m.grade, m.major].filter(Boolean).join(' · ') || '档案信息未补充' }}</span>
              </template>
              <el-input v-else v-model="m.name" placeholder="姓名" style="width: 120px" />
              <el-input v-model="m.student_no" placeholder="学号（可手填）" style="width: 170px" />
              <el-select v-model="m.role" style="width: 92px">
                <el-option label="队员" value="队员" />
                <el-option label="队长" value="队长" />
              </el-select>
              <el-button type="danger" :icon="Delete" size="small" circle plain @click="removeMember(idx)" />
            </div>
            <el-button size="small" :icon="Plus" plain @click="addMember">手工添加成员</el-button>
          </div>
        </div>

        <el-form-item label="备注">
          <el-input v-model="form.notes" type="textarea" :rows="2" placeholder="队伍分工、赛程备注等" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSubmit">保 存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="importVisible" title="批量导入学生赛事" width="760px" :close-on-click-modal="false">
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
            支持 .xlsx / .csv，第一行为表头；比赛名称需与比赛库一致，学生成员用分号分隔、姓名与学号用冒号分隔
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
          <el-table-column prop="row" label="行号" width="72" align="center" />
          <el-table-column label="比赛名称" min-width="160">
            <template #default="{ row }">
              <span v-if="row.competition_title">{{ row.competition_title }}</span>
              <span v-else class="text-muted">—</span>
            </template>
          </el-table-column>
          <el-table-column label="队伍" width="120">
            <template #default="{ row }">
              <span v-if="row.team_name">{{ row.team_name }}</span>
              <span v-else class="text-muted">—</span>
            </template>
          </el-table-column>
          <el-table-column prop="reason" label="失败原因" min-width="220" />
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
import { Plus, Delete, UserFilled, Upload, UploadFilled, Download, InfoFilled } from '@element-plus/icons-vue'
import { studentCompetitionApi, competitionApi, userApi, studentApi } from '@/api'
import { COMPETITION_STATUSES, competitionStatusClass as statusClass } from '@/constants/competitionStatus'

const list = ref([])
const loading = ref(false)
const keyword = ref('')
const statusFilter = ref('')
const dialogVisible = ref(false)
const isEdit = ref(false)
const editId = ref(null)
const saving = ref(false)
const formRef = ref(null)
const competitions = ref([])
const teachers = ref([])
const students = ref([])
const studentsLoading = ref(false)
const archiveIds = ref([])
const selectedComp = ref(null)
// 奖项设置是比赛库字段：弹窗里直接编辑该场比赛的奖项设置
const awardSetup = ref('')
const awardSetupOriginal = ref('')
const importVisible = ref(false)
const importing = ref(false)
const selectedFile = ref(null)
const importResult = ref(null)
const uploadRef = ref(null)
const importHeaders = ['比赛名称', '队伍', '赛道', '预赛成绩', '决赛成绩', '状态', '学生成员']

const form = reactive({
  competition_id: null,
  teacher_id: null,
  team_name: '',
  track_name: '',
  preliminary_result: '',
  final_result: '',
  status: '',
  notes: '',
  members: [{ name: '', student_no: '', role: '队员' }]
})

const rules = {
  competition_id: [{ required: true, message: '请选择比赛', trigger: 'change' }],
  teacher_id: [{ required: true, message: '请选择指导教师', trigger: 'change' }],
  team_name: [{ required: true, message: '请输入队伍名称', trigger: 'blur' }]
}

const emptyMember = () => ({ name: '', student_no: '', role: '队员' })

// 从学生档案选中的成员带 student_id，手工添加的成员不带，便于区分来源
const addMember = () => {
  form.members.push(emptyMember())
}

const removeMember = (idx) => {
  const [removed] = form.members.splice(idx, 1)
  if (removed?.student_id) {
    archiveIds.value = archiveIds.value.filter((id) => id !== removed.student_id)
  }
}

const loadStudents = async () => {
  studentsLoading.value = true
  try {
    const params = form.teacher_id ? { teacher_id: form.teacher_id } : {}
    students.value = await studentApi.list(params)
  } catch (e) {
    students.value = []
  } finally {
    studentsLoading.value = false
  }
}

// 归档成员行：保留已填学号/角色，丢掉取消勾选的档案成员
const onArchiveChange = (ids) => {
  const selected = ids
    .map((id) => students.value.find((s) => s.id === id))
    .filter(Boolean)
  const previous = new Map(
    form.members.filter((m) => m.student_id).map((m) => [m.student_id, m])
  )
  const manualRows = form.members.filter((m) => !m.student_id && (m.name || '').trim())
  const archiveRows = selected.map((s) => {
    const prev = previous.get(s.id)
    return {
      student_id: s.id,
      name: s.name,
      student_no: prev?.student_no || '',
      role: prev?.role || '队员',
      grade: s.grade || '',
      major: s.major || ''
    }
  })
  form.members = archiveRows.length || manualRows.length
    ? [...archiveRows, ...manualRows]
    : [emptyMember()]
}

// 编辑历史记录时，按姓名把已有成员和档案对应起来，回显为已选中
const syncMembersWithArchive = () => {
  const byName = new Map(students.value.map((s) => [(s.name || '').trim(), s]))
  const ids = []
  form.members.forEach((m) => {
    const matched = byName.get((m.name || '').trim())
    if (!matched) return
    m.student_id = matched.id
    m.grade = matched.grade || ''
    m.major = matched.major || ''
    ids.push(matched.id)
  })
  archiveIds.value = [...new Set(ids)]
}

const onTeacherChange = async () => {
  form.members = form.members.filter((m) => !m.student_id)
  if (!form.members.length) form.members = [emptyMember()]
  archiveIds.value = []
  await loadStudents()
}

const onCompetitionChange = (val) => {
  selectedComp.value = competitions.value.find(c => c.id === val) || null
  awardSetup.value = selectedComp.value?.award_setup || ''
  awardSetupOriginal.value = awardSetup.value
}

// 列表里奖项设置只显示摘要，完整内容通过悬浮提示查看
const awardSummary = (text) => {
  const compact = (text || '').replace(/\s+/g, ' ').trim()
  return compact.length > 24 ? `${compact.slice(0, 24)}…` : compact
}

// 奖项设置改动后写回比赛库，影响该比赛下的所有记录
const syncAwardSetup = async () => {
  const current = (awardSetup.value || '').trim()
  if (current === (awardSetupOriginal.value || '').trim()) return
  const updated = await competitionApi.updateAwardSetup(form.competition_id, {
    award_setup: current || null
  })
  const target = competitions.value.find(c => c.id === form.competition_id)
  if (target) target.award_setup = updated.award_setup
  if (selectedComp.value?.id === form.competition_id) selectedComp.value.award_setup = updated.award_setup
  awardSetupOriginal.value = current
}

const loadList = async () => {
  loading.value = true
  try {
    list.value = await studentCompetitionApi.list({
      keyword: keyword.value || undefined,
      status: statusFilter.value || undefined
    })
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  keyword.value = ''
  statusFilter.value = ''
  loadList()
}

const loadOptions = async () => {
  try {
    competitions.value = await competitionApi.list({ audience: 'student' })
  } catch (e) {}
  try {
    teachers.value = await userApi.list({ role: 'teacher' })
  } catch (e) {
    teachers.value = await userApi.list({})
  }
}

const onAdd = () => {
  isEdit.value = false
  editId.value = null
  form.competition_id = null
  form.teacher_id = null
  form.team_name = ''
  form.track_name = ''
  form.preliminary_result = ''
  form.final_result = ''
  form.status = ''
  form.notes = ''
  form.members = [emptyMember()]
  archiveIds.value = []
  selectedComp.value = null
  awardSetup.value = ''
  awardSetupOriginal.value = ''
  dialogVisible.value = true
  loadStudents()
}

const onEdit = async (row) => {
  isEdit.value = true
  editId.value = row.id
  form.competition_id = row.competition_id
  form.teacher_id = row.teacher_id
  form.team_name = row.team_name
  form.track_name = row.track_name || ''
  form.preliminary_result = row.preliminary_result || ''
  form.final_result = row.final_result || ''
  form.status = row.status || ''
  form.notes = row.notes || ''
  form.members = (row.members || []).map(m => ({
    name: m.name,
    student_no: m.student_no || '',
    role: m.role || '队员'
  }))
  if (!form.members.length) {
    form.members = [emptyMember()]
  }
  archiveIds.value = []
  // 回显比赛详情
  onCompetitionChange(row.competition_id)
  dialogVisible.value = true
  await loadStudents()
  syncMembersWithArchive()
}

const onSubmit = async () => {
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    saving.value = true
    try {
      // 先同步比赛本身的奖项设置，再保存本条学生赛事记录
      await syncAwardSetup()
      const payload = {
        competition_id: form.competition_id,
        teacher_id: form.teacher_id,
        team_name: form.team_name,
        track_name: form.track_name || undefined,
        preliminary_result: form.preliminary_result || undefined,
        final_result: form.final_result || undefined,
        status: form.status || undefined,
        notes: form.notes || undefined,
        members: form.members.filter(m => m.name.trim())
          .map(m => ({
            name: m.name.trim(),
            student_no: m.student_no || undefined,
            role: m.role
          }))
      }
      if (isEdit.value) {
        await studentCompetitionApi.update(editId.value, payload)
        ElMessage.success('已更新')
      } else {
        await studentCompetitionApi.create(payload)
        ElMessage.success('已创建')
      }
      dialogVisible.value = false
      loadList()
    } catch (e) {
      // 错误由 request 拦截器处理
    } finally {
      saving.value = false
    }
  })
}

const onDelete = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除「${row.team_name || row.competition_title}」的学生赛事记录？`, '提示', { type: 'warning' })
    await studentCompetitionApi.remove(row.id)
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
    const blob = await studentCompetitionApi.importTemplate()
    const url = window.URL.createObjectURL(new Blob([blob]))
    const link = document.createElement('a')
    link.href = url
    link.download = '学生赛事导入模板.xlsx'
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
    const result = await studentCompetitionApi.importCompetitions(formData)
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
  loadOptions()
})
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

.sched span {
  display: flex;
  gap: 6px;
  font-size: 12px;
  color: var(--ink-soft);
  font-variant-numeric: tabular-nums;
}

.sched em {
  flex-shrink: 0;
  font-style: normal;
  font-size: 10.5px;
  color: var(--ink-muted);
}

.member-count {
  display: inline-block;
  margin-left: 2px;
  font-size: 11px;
  color: var(--ink-muted);
}

.member-list {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
  width: 100%;
}

.member-row {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.member-row__name {
  width: 120px;
  justify-content: center;
}

.member-row__meta {
  width: 170px;
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.student-chip {
  display: inline-flex;
  align-items: baseline;
  gap: 3px;
  padding: 2px 9px;
  margin: 2px 4px 2px 0;
  border-radius: 6px;
  background: var(--tint-indigo);
  color: var(--indigo);
  font-size: 12.5px;
  line-height: 1.6;
}

.student-chip__star {
  color: var(--brass);
  font-size: 10px;
}

.student-chip__no {
  font-size: 10.5px;
  color: var(--ink-muted);
}

.comp-detail-card {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 22px;
  margin: -2px 0 20px;
  padding: 12px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--el-fill-color-lighter);
  font-size: 12.5px;
  color: var(--ink-soft);
}

.comp-detail-card__item span {
  margin-right: 6px;
  color: var(--ink-muted);
}

.comp-detail-card__item--wide {
  flex: 1 1 100%;
  white-space: pre-wrap;
  line-height: 1.6;
}

.result-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  width: 100%;
}

.award-scope-tip {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--warning);
}

.award-summary {
  display: inline-block;
  max-width: 100%;
  font-size: 12.5px;
  color: var(--ink-soft);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  vertical-align: bottom;
}

.result-grid .el-input {
  flex: 1 1 200px;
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
</style>
