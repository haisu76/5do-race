<template>
  <el-dialog
    :model-value="visible"
    :title="isEdit ? '编辑比赛' : '新增比赛'"
    width="780px"
    :close-on-click-modal="false"
    @update:model-value="emit('update:visible', $event)"
    @close="onClose"
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="92px"
    >
      <div class="form-section">
        <h3 class="form-section__title">基本信息</h3>
        <el-form-item label="比赛名称" prop="title">
          <el-input v-model="form.title" placeholder="如：全国大学生物联网设计竞赛" />
        </el-form-item>
        <el-form-item label="届次">
          <el-input v-model="form.session" placeholder="如：2024年第16届" style="width: 300px" />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="主办方">
              <el-input v-model="form.organizer" placeholder="如：教育部" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="承办方">
              <el-input v-model="form.host" placeholder="如：北京大学" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="地点">
              <el-input v-model="form.location" placeholder="如：北京" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="独立赛道">
              <el-switch v-model="form.is_independent_track" />
              <span class="field-tip" style="margin: 0 0 0 10px">高校独立赛道</span>
            </el-form-item>
          </el-col>
        </el-row>
      </div>

      <div class="form-section">
        <h3 class="form-section__title">赛事属性</h3>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="8">
            <el-form-item label="级别">
              <el-select v-model="form.level" placeholder="请选择" clearable style="width: 100%">
                <el-option v-for="l in LEVELS" :key="l" :label="l" :value="l" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="9">
            <el-form-item label="类型">
              <el-select v-model="form.type" placeholder="请选择" multiple collapse-tags collapse-tags-tooltip clearable style="width: 100%">
                <el-option v-for="t in TYPES" :key="t" :label="t" :value="t" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="7">
            <el-form-item label="状态">
              <el-select v-model="form.status" placeholder="请选择" clearable style="width: 100%">
                <el-option v-for="s in COMPETITION_STATUSES" :key="s" :label="s" :value="s" />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="参与人员">
              <el-select
                v-model="participantNames"
                multiple
                filterable
                allow-create
                default-first-option
                :reserve-keyword="false"
                :loading="teacherLoading"
                placeholder="从教师档案多选，或输入姓名后回车添加"
                style="width: 100%"
              >
                <el-option
                  v-for="t in teacherOptions"
                  :key="t.id"
                  :label="t.name"
                  :value="t.name"
                >
                  <span>{{ t.name }}</span>
                  <span v-if="t.department || t.research_area" style="float: right; margin-left: 16px; font-size: 12px; color: var(--ink-muted)">
                    {{ [t.department, t.research_area].filter(Boolean).join(' · ') }}
                  </span>
                </el-option>
              </el-select>
              <div class="field-tip">从教师档案选择；档案未录入的教师可直接输入姓名后回车添加</div>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="作品名称">
              <el-input v-model="form.work_name" placeholder="如：智能安防系统" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="推荐指数">
          <el-rate
            v-model="form.weight"
            :max="5"
            :clearable="false"
            color="var(--brass)"
            void-color="var(--line-strong)"
          />
          <span class="field-tip" style="margin: 0 0 0 12px">1–5 星，星级越高越推荐，用于排序与筛选</span>
        </el-form-item>
        <el-form-item label="奖项设置">
          <el-input
            v-model="form.award_setup"
            type="textarea"
            :rows="3"
            resize="vertical"
            placeholder="如：一等奖 1 名（奖金 5000 元 + 证书）、二等奖 2 名、三等奖 3 名，可留空"
          />
          <div class="field-tip">这场比赛本身设置了哪些奖（奖项、名额、奖金或证书规则），属于比赛信息，不是参赛结果</div>
        </el-form-item>
      </div>

      <div class="form-section">
        <h3 class="form-section__title">比赛形式</h3>
        <el-form-item label="初赛形式">
          <el-input
            v-model="form.preliminary_format"
            type="textarea"
            :rows="2"
            resize="vertical"
            placeholder="如：线上理论笔试 + 作品提交，可留空"
          />
        </el-form-item>
        <el-form-item label="决赛形式">
          <el-input
            v-model="form.final_format"
            type="textarea"
            :rows="2"
            resize="vertical"
            placeholder="如：现场答辩 + 实操演示，可留空"
          />
        </el-form-item>
      </div>

      <div class="form-section">
        <h3 class="form-section__title">时间节点</h3>
        <el-row :gutter="16">
          <el-col :xs="24" :sm="8">
            <el-form-item label="报名截止">
              <el-date-picker v-model="form.registration_deadline" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="8">
            <el-form-item label="初赛时间">
              <el-date-picker v-model="form.preliminary_date" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="8">
            <el-form-item label="决赛时间">
              <el-date-picker v-model="form.final_date" type="date" value-format="YYYY-MM-DD" placeholder="选择日期" style="width: 100%" />
            </el-form-item>
          </el-col>
        </el-row>
      </div>

      <div class="form-section" style="margin-bottom: 0">
        <h3 class="form-section__title">补充说明</h3>
        <el-form-item label="官网链接">
          <el-input v-model="form.official_url" placeholder="https://" />
        </el-form-item>
        <el-form-item label="赛制描述">
          <el-input v-model="form.description" type="textarea" :rows="4" placeholder="比赛简介、赛制说明、评审规则等" />
        </el-form-item>
      </div>
    </el-form>
    <template #footer>
      <el-button @click="emit('update:visible', false)">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSubmit">保 存</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { competitionApi, teacherProfileApi } from '@/api'
import { COMPETITION_STATUSES } from '@/constants/competitionStatus'

const props = defineProps({
  visible: Boolean,
  record: Object
})
const emit = defineEmits(['update:visible', 'saved'])

const LEVELS = ['国际级', '国家级', '省级', '校级', '其他']
const TYPES = ['CTF', '对抗赛', '实践赛', '作品赛', '项目', '其他']

const isEdit = computed(() => !!props.record?.id)
const formRef = ref()
const saving = ref(false)

// 参与人员：从教师档案多选，选中姓名写回 participants 字段
const teacherProfiles = ref([])
const teacherLoading = ref(false)
const participantNames = ref([])
const PARTICIPANT_SPLIT = /[,，、;；]+/

const splitParticipants = (text) => (text || '')
  .split(PARTICIPANT_SPLIT)
  .map((name) => name.trim())
  .filter(Boolean)

// 档案允许重名，下拉按姓名去重；同名教师只需选一次
const teacherOptions = computed(() => {
  const seen = new Set()
  return teacherProfiles.value.filter((t) => {
    const name = (t.name || '').trim()
    if (!name || seen.has(name)) return false
    seen.add(name)
    return true
  })
})

const loadTeacherProfiles = async () => {
  teacherLoading.value = true
  try {
    teacherProfiles.value = await teacherProfileApi.list()
  } catch (e) {
    teacherProfiles.value = []
  } finally {
    teacherLoading.value = false
  }
}

onMounted(loadTeacherProfiles)

const form = reactive({
  title: '',
  session: '',
  organizer: '',
  host: '',
  location: '',
  preliminary_date: null,
  final_date: null,
  registration_deadline: null,
  preliminary_format: '',
  final_format: '',
  award_setup: '',
  level: '',
  status: '',
  type: [],
  description: '',
  official_url: '',
  participants: '',
  work_name: '',
  weight: 3,
  is_independent_track: false
})

const rules = {
  title: [{ required: true, message: '请输入比赛名称', trigger: 'blur' }]
}

const reset = () => {
  Object.assign(form, {
    title: '',
    session: '',
    organizer: '',
    host: '',
    location: '',
    preliminary_date: null,
    final_date: null,
    registration_deadline: null,
    preliminary_format: '',
    final_format: '',
    award_setup: '',
    level: '',
    status: '',
    type: [],
    description: '',
    official_url: '',
    participants: '',
    work_name: '',
    weight: 3,
    is_independent_track: false,
    audience: 'teacher'
  })
  participantNames.value = []
}

watch(() => props.record, (val) => {
  if (val) {
    const data = { ...val }
    // 兼容后端返回的 type（可能是 JSON 字符串或数组）
    if (typeof data.type === 'string') {
      try {
        data.type = JSON.parse(data.type)
      } catch {
        data.type = data.type ? [data.type] : []
      }
    }
    if (!Array.isArray(data.type)) {
      data.type = data.type ? [data.type] : []
    }
    Object.assign(form, data)
    // 历史数据里参与人员是逗号分隔的字符串，回显为多选值
    participantNames.value = splitParticipants(data.participants)
  } else {
    reset()
  }
}, { immediate: true })

const onClose = () => {
  formRef.value?.resetFields()
}

const onSubmit = async () => {
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    saving.value = true
    try {
      const names = participantNames.value.map((name) => name.trim()).filter(Boolean)
      const payload = { ...form, participants: names.join('、') || null }
      if (isEdit.value) {
        await competitionApi.update(props.record.id, payload)
        ElMessage.success('已更新')
      } else {
        await competitionApi.create(payload)
        ElMessage.success('已创建')
      }
      emit('saved')
      emit('update:visible', false)
    } finally {
      saving.value = false
    }
  })
}
</script>
