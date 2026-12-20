<template>
  <el-dialog
    :model-value="visible"
    width="560px"
    :close-on-click-modal="false"
    @update:model-value="emit('update:visible', $event)"
  >
    <template #header>
      <div class="dialog-head">
        <p class="eyebrow" style="margin-bottom: 4px">Participate</p>
        <h3 class="dialog-title">关联参赛</h3>
      </div>
    </template>

    <div class="comp-strip">
      <span class="comp-strip__label">目标比赛</span>
      <span class="comp-strip__title">{{ competition?.title }}</span>
    </div>

    <div class="comp-timeline">
      <span class="comp-timeline__label">时间节点</span>
      <span><em>初赛</em>{{ competition?.preliminary_date || '—' }}</span>
      <span><em>决赛</em>{{ competition?.final_date || '—' }}</span>
    </div>

    <el-tabs v-model="activeTab" class="participate-tabs">
      <el-tab-pane label="教师自己参加" name="teacher">
        <el-form ref="tFormRef" :model="tForm" :rules="tRules" label-width="88px">
          <el-form-item label="参赛角色" prop="role">
            <el-radio-group v-model="tForm.role">
              <el-radio value="队长">队长</el-radio>
              <el-radio value="队员">队员</el-radio>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="队伍名称">
            <el-input v-model="tForm.team_name" placeholder="如：智能计算团队" />
          </el-form-item>
          <el-form-item label="赛道名称">
            <el-input v-model="tForm.track_name" placeholder="如：人工智能赛道" />
          </el-form-item>
          <el-form-item label="最终成绩">
            <div class="result-grid">
              <el-input v-model="tForm.preliminary_result" placeholder="预赛成绩，如：第 3 名 / 85 分">
                <template #prepend>预赛</template>
              </el-input>
              <el-input v-model="tForm.final_result" placeholder="决赛成绩，如：一等奖 / 92 分">
                <template #prepend>决赛</template>
              </el-input>
            </div>
          </el-form-item>
          <el-form-item label="成绩备注">
            <el-input v-model="tForm.result_notes" type="textarea" :rows="3" placeholder="成绩、排名或评审反馈" />
          </el-form-item>
        </el-form>
      </el-tab-pane>

      <el-tab-pane label="指导学生参加" name="student">
        <el-form ref="sFormRef" :model="sForm" :rules="sRules" label-width="88px">
          <el-row :gutter="16">
            <el-col :span="14">
              <el-form-item label="队伍名称">
                <el-input v-model="sForm.team_name" placeholder="如：创新先锋队" />
              </el-form-item>
            </el-col>
            <el-col :span="10">
              <el-form-item label="学生人数">
                <el-input-number v-model="sForm.student_count" :min="1" controls-position="right" style="width: 100%" />
              </el-form-item>
            </el-col>
          </el-row>
          <el-form-item label="赛道名称">
            <el-input v-model="sForm.track_name" placeholder="如：人工智能赛道" />
          </el-form-item>
          <el-form-item label="档案选择">
            <el-select
              v-model="studentIds"
              multiple
              filterable
              :loading="studentsLoading"
              placeholder="从学生档案多选，可搜索姓名 / 专业"
              style="width: 100%"
              @change="onStudentArchiveChange"
            >
              <el-option v-for="s in students" :key="s.id" :label="s.name" :value="s.id">
                <span>{{ s.name }}</span>
                <span
                  v-if="s.grade || s.major"
                  style="float: right; margin-left: 16px; font-size: 12px; color: var(--ink-muted)"
                >{{ [s.grade, s.major].filter(Boolean).join(' · ') }}</span>
              </el-option>
            </el-select>
            <div class="field-tip">档案未录入的学生可用下方「手工添加学生」直接填写</div>
          </el-form-item>
          <el-form-item label="学生名单">
            <div class="member-list">
              <div v-for="(m, idx) in sForm.members" :key="m.student_id ? `archive-${m.student_id}` : `manual-${idx}`" class="member-row">
                <template v-if="m.student_id">
                  <el-tag size="small" effect="plain" class="member-row__name">{{ m.name }}</el-tag>
                  <span class="member-row__meta">{{ [m.grade, m.major].filter(Boolean).join(' · ') || '档案信息未补充' }}</span>
                </template>
                <el-input v-else v-model="m.name" placeholder="姓名" style="width: 118px" />
                <el-input v-model="m.student_no" placeholder="学号（可手填）" style="width: 150px" />
                <el-input v-model="m.role" placeholder="角色" style="width: 96px" />
                <el-button type="danger" :icon="Delete" size="small" circle plain @click="removeMember(idx)" />
              </div>
              <el-button :icon="Plus" size="small" plain @click="addMember">手工添加学生</el-button>
            </div>
          </el-form-item>
          <el-form-item label="最终成绩">
            <div class="result-grid">
              <el-input v-model="sForm.preliminary_result" placeholder="预赛成绩，如：第 3 名 / 85 分">
                <template #prepend>预赛</template>
              </el-input>
              <el-input v-model="sForm.final_result" placeholder="决赛成绩，如：一等奖 / 92 分">
                <template #prepend>决赛</template>
              </el-input>
            </div>
          </el-form-item>
          <el-form-item label="备注">
            <el-input v-model="sForm.notes" type="textarea" :rows="3" placeholder="队伍分工、赛程备注等" />
          </el-form-item>
        </el-form>
      </el-tab-pane>
    </el-tabs>

    <template #footer>
      <el-button @click="emit('update:visible', false)">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSubmit">保 存</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, reactive, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus, Delete } from '@element-plus/icons-vue'
import { useUserStore } from '@/store/user'
import { teacherCompetitionApi, studentCompetitionApi, studentApi } from '@/api'

const props = defineProps({
  visible: Boolean,
  competition: Object
})
const emit = defineEmits(['update:visible', 'saved'])
const userStore = useUserStore()

const activeTab = ref('teacher')
const saving = ref(false)
const tFormRef = ref()
const sFormRef = ref()

const tForm = reactive({ role: '队员', team_name: '', track_name: '', preliminary_result: '', final_result: '', result_notes: '' })
const tRules = { role: [{ required: true, message: '请选择角色', trigger: 'change' }] }

const sForm = reactive({ team_name: '', track_name: '', student_count: 1, preliminary_result: '', final_result: '', notes: '', members: [] })
const sRules = {}

const students = ref([])
const studentsLoading = ref(false)
const studentIds = ref([])

const emptyMember = () => ({ name: '', student_no: '', role: '队员' })

const loadStudents = async () => {
  if (!userStore.user?.id) return
  studentsLoading.value = true
  try {
    students.value = await studentApi.list({ teacher_id: userStore.user.id })
  } catch (e) {
    students.value = []
  } finally {
    studentsLoading.value = false
  }
}

const resetForms = () => {
  Object.assign(tForm, { role: '队员', team_name: '', track_name: '', preliminary_result: '', final_result: '', result_notes: '' })
  Object.assign(sForm, { team_name: '', track_name: '', student_count: 1, preliminary_result: '', final_result: '', notes: '', members: [] })
  studentIds.value = []
}

watch(() => props.visible, (v) => {
  if (v) {
    resetForms()
    activeTab.value = 'teacher'
    loadStudents()
  }
})

const addMember = () => {
  sForm.members.push(emptyMember())
}
const removeMember = (idx) => {
  const [removed] = sForm.members.splice(idx, 1)
  if (removed?.student_id) {
    studentIds.value = studentIds.value.filter((id) => id !== removed.student_id)
  }
}

// 从学生档案多选：带出姓名与年级专业，取消勾选时移除对应成员行
const onStudentArchiveChange = (ids) => {
  const selected = ids
    .map((id) => students.value.find((s) => s.id === id))
    .filter(Boolean)
  const previous = new Map(
    sForm.members.filter((m) => m.student_id).map((m) => [m.student_id, m])
  )
  const manualRows = sForm.members.filter((m) => !m.student_id && (m.name || '').trim())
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
  sForm.members = [...archiveRows, ...manualRows]
}

const onSubmit = async () => {
  saving.value = true
  try {
    if (activeTab.value === 'teacher') {
      await tFormRef.value.validate()
      await teacherCompetitionApi.create({
        user_id: userStore.user.id,
        competition_id: props.competition.id,
        role: tForm.role,
        team_name: tForm.team_name || null,
        track_name: tForm.track_name || null,
        preliminary_result: tForm.preliminary_result || null,
        final_result: tForm.final_result || null,
        result_notes: tForm.result_notes || null
      })
    } else {
      await sFormRef.value.validate()
      const validMembers = sForm.members
        .filter(m => m.name?.trim())
        .map(m => ({
          name: m.name.trim(),
          student_no: m.student_no || undefined,
          role: m.role || '队员'
        }))
      await studentCompetitionApi.create({
        teacher_id: userStore.user.id,
        competition_id: props.competition.id,
        team_name: sForm.team_name || null,
        track_name: sForm.track_name || null,
        preliminary_result: sForm.preliminary_result || null,
        final_result: sForm.final_result || null,
        student_count: validMembers.length || sForm.student_count,
        notes: sForm.notes || null,
        members: validMembers
      })
    }
    ElMessage.success('已添加')
    emit('saved')
    emit('update:visible', false)
  } finally {
    saving.value = false
  }
}
</script>

<style scoped>
.dialog-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 600;
}

.comp-strip {
  display: flex;
  align-items: baseline;
  gap: 10px;
  padding: 12px 16px;
  margin-bottom: 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--el-fill-color-lighter);
}

.comp-strip__label {
  flex-shrink: 0;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--brass);
}

.comp-strip__title {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}

.comp-timeline {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 6px 18px;
  margin: -8px 0 16px;
  font-size: 12.5px;
  color: var(--ink-soft);
  font-variant-numeric: tabular-nums;
}

.comp-timeline__label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--brass);
}

.comp-timeline em {
  margin-right: 5px;
  font-style: normal;
  font-size: 10.5px;
  color: var(--ink-muted);
}

.result-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  width: 100%;
}

.result-grid .el-input {
  flex: 1 1 190px;
}

.participate-tabs :deep(.el-tabs__header) {
  margin-bottom: 18px;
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
  width: 118px;
  justify-content: center;
}

.member-row__meta {
  width: 150px;
  font-size: 12px;
  color: var(--ink-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
