<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Discover Competitions</p>
        <h1 class="page-title">
          发现比赛
          <span v-if="status" class="page-title__count">
            教师 {{ status.total_teacher }} · 学生 {{ status.total_student }}
          </span>
        </h1>
        <p class="page-subtitle">按教师、学生两套关键词定时检索赛事线索，结果自动汇总到「优选赛事」</p>
      </div>
      <div class="page-actions">
        <el-tooltip
          :disabled="providerConfigured"
          content="搜索数据源未配置，暂时无法执行搜索"
          placement="bottom"
        >
          <el-dropdown trigger="click" :disabled="!canRun" @command="triggerRun">
            <el-button type="primary" :loading="triggering" :disabled="!canRun">
              <el-icon style="margin-right: 5px"><Search /></el-icon>
              立即搜索
              <el-icon class="el-icon--right"><ArrowDown /></el-icon>
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="teacher">仅教师赛事</el-dropdown-item>
                <el-dropdown-item command="student">仅学生赛事</el-dropdown-item>
                <el-dropdown-item command="both" divided>教师 + 学生</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </el-tooltip>
      </div>
    </div>

    <div class="run-bar">
      <span class="run-bar__label">立即搜索时间范围</span>
      <TimeRangeFilter
        :model-value="runRange"
        size="small"
        :disabled="triggering"
        @update:model-value="updateRunRange"
      />
      <span class="run-bar__hint">
        按报名截止时间筛选，没有截止时间时按比赛日期；未识别到日期的条目不会收录
      </span>
    </div>

    <div v-if="loading" class="panel">
      <div class="panel__body">
        <el-skeleton :rows="6" animated />
      </div>
    </div>

    <div v-else class="auto-layout">
      <div class="auto-main">
        <el-alert
          v-if="!providerConfigured"
          type="warning"
          :closable="false"
          show-icon
          title="搜索数据源未配置，发现比赛不会执行"
        >
          <p class="source-alert__body">
            当前数据源：{{ providerLabel }}；缺少配置项：{{ missingText }}。
            请在后端环境变量中补齐后重启服务（SearXNG / 通用网关需 SEARCH_API_URL，Tavily / SerpAPI / 博查需 SEARCH_API_KEY）。
            配置完成前，启用开关与「立即搜索」不可用。
          </p>
        </el-alert>

        <section class="panel">
          <div class="panel__head">
            <h2 class="panel__title">搜索配置</h2>
            <span class="panel__hint">修改后点击「保存配置」生效</span>
          </div>
          <div class="panel__body">
            <div class="switch-row">
              <div class="switch-row__main">
                <p class="switch-row__title">启用定时推荐检索</p>
                <p class="switch-row__desc">开启后按所选频率自动检索，新线索会写入优选赛事</p>
              </div>
              <el-switch v-model="form.enabled" :disabled="!providerConfigured" />
            </div>

            <div class="config-block">
              <p class="config-block__label">执行频率</p>
              <el-radio-group v-model="form.frequency">
                <el-radio-button value="realtime">实时</el-radio-button>
                <el-radio-button value="daily">每天</el-radio-button>
                <el-radio-button value="weekly">每周</el-radio-button>
              </el-radio-group>
              <p class="field-tip">{{ frequencyHint }}</p>
            </div>

            <div v-for="group in keywordGroups" :key="group.field" class="config-block">
              <div class="keyword-block__head">
                <p class="config-block__label">{{ group.label }}</p>
                <span class="keyword-block__count mono-num">
                  {{ form[group.field].length }} / {{ maxKeywords }}
                </span>
              </div>
              <div class="keyword-editor">
                <el-tag
                  v-for="(keyword, index) in form[group.field]"
                  :key="`${group.field}-${keyword}`"
                  class="keyword-tag"
                  closable
                  @close="removeKeyword(group.field, index)"
                >
                  {{ keyword }}
                </el-tag>
                <el-input
                  v-model="drafts[group.audience]"
                  class="keyword-editor__input"
                  size="small"
                  placeholder="输入关键词后按回车添加"
                  :disabled="form[group.field].length >= maxKeywords"
                  @keyup.enter="addKeyword(group)"
                />
                <el-button
                  size="small"
                  :disabled="form[group.field].length >= maxKeywords"
                  @click="addKeyword(group)"
                >
                  添加
                </el-button>
              </div>
              <p class="field-tip">{{ group.hint }}</p>
            </div>

            <div class="config-actions">
              <el-button type="primary" :loading="saving" @click="saveConfig">保存配置</el-button>
              <el-button :disabled="saving" @click="resetForm">撤销修改</el-button>
            </div>
          </div>
        </section>
      </div>

      <aside class="auto-side">
        <section class="panel">
          <div class="panel__head">
            <h2 class="panel__title">调度与数据源</h2>
            <el-button size="small" link type="primary" :loading="statusLoading" @click="loadStatus()">
              刷新
            </el-button>
          </div>
          <div class="panel__body">
            <div class="status-source">
              <span class="status-source__label">数据源</span>
              <span class="status-source__name">{{ providerLabel }}</span>
              <span class="pill" :class="providerConfigured ? 'pill--success' : 'pill--warning'">
                <span class="pill__dot" />{{ providerConfigured ? '已配置' : '未配置' }}
              </span>
            </div>
            <p v-if="!providerConfigured" class="field-tip">
              缺少 {{ missingText }}，请在后端环境变量中补齐并重启服务。
            </p>

            <dl class="kv-list status-list">
              <div class="kv">
                <dt class="kv__label">启用状态</dt>
                <dd class="kv__value">{{ status?.enabled ? '已启用' : '已停用' }}</dd>
              </div>
              <div class="kv">
                <dt class="kv__label">调度状态</dt>
                <dd class="kv__value">
                  <span class="pill" :class="schedulePill.cls">
                    <span class="pill__dot" />{{ schedulePill.text }}
                  </span>
                </dd>
              </div>
              <div class="kv">
                <dt class="kv__label">下次执行</dt>
                <dd class="kv__value mono-num">{{ nextRunText }}</dd>
              </div>
              <div class="kv">
                <dt class="kv__label">当前任务</dt>
                <dd class="kv__value">{{ activeRunText }}</dd>
              </div>
              <div class="kv">
                <dt class="kv__label">最近执行</dt>
                <dd class="kv__value">
                  <span class="last-run">教师：{{ lastRunText('teacher') || '尚未执行' }}</span>
                  <span class="last-run">学生：{{ lastRunText('student') || '尚未执行' }}</span>
                </dd>
              </div>
            </dl>

            <div class="status-stats">
              <div class="status-stat">
                <span class="status-stat__label">教师线索</span>
                <span class="status-stat__value mono-num">{{ status?.total_teacher ?? 0 }}</span>
                <span class="status-stat__sub">未读 {{ status?.unread_teacher ?? 0 }}</span>
              </div>
              <div class="status-stat">
                <span class="status-stat__label">学生线索</span>
                <span class="status-stat__value mono-num">{{ status?.total_student ?? 0 }}</span>
                <span class="status-stat__sub">未读 {{ status?.unread_student ?? 0 }}</span>
              </div>
            </div>

            <el-button class="status-link" size="small" @click="goRecommended">查看优选赛事</el-button>
          </div>
        </section>
      </aside>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search, ArrowDown } from '@element-plus/icons-vue'
import { autoSearchApi } from '@/api'
import TimeRangeFilter from '@/components/TimeRangeFilter.vue'

const WEEKDAY_LABELS = { mon: '一', tue: '二', wed: '三', thu: '四', fri: '五', sat: '六', sun: '日' }

const router = useRouter()

const loading = ref(true)
const saving = ref(false)
const statusLoading = ref(false)
const triggering = ref(false)
const status = ref(null)
const meta = ref({})

const form = reactive({
  enabled: false,
  frequency: 'daily',
  teacher_keywords: [],
  student_keywords: []
})
const drafts = reactive({ teacher: '', student: '' })
// 立即搜索时的时间范围：一个月内 / 半年内 / 一年内 / 自定义起止时间
const runRange = reactive({ type: 'one_year', start_date: '', end_date: '' })
const updateRunRange = (value) => Object.assign(runRange, value)

const keywordGroups = [
  {
    field: 'teacher_keywords',
    audience: 'teacher',
    label: '教师赛事关键词',
    hint: '多个关键词分别添加；全部删除后回退到系统搜索关键词。'
  },
  {
    field: 'student_keywords',
    audience: 'student',
    label: '学生赛事关键词',
    hint: '多个关键词分别添加；全部删除后回退到系统默认学生关键词。'
  }
]

const pad = (value) => String(value).padStart(2, '0')

const formatTime = (value) => {
  if (!value) return ''
  let text = String(value)
  // SQLite 存储的 UTC 时间通常不带时区标记，补上 Z 避免被当作本地时间解析
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?$/.test(text)) text += 'Z'
  const date = new Date(text)
  if (Number.isNaN(date.getTime())) return String(value)
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`
}

const providerConfigured = computed(() => !!meta.value.provider_configured)
const providerLabel = computed(() => meta.value.provider_label || '未识别数据源')
const missingText = computed(() => (meta.value.provider_missing || []).join('、') || '搜索配置项')
const maxKeywords = computed(() => meta.value.max_keywords || 10)

const applyConfig = (data) => {
  meta.value = {
    provider_label: data.provider_label,
    provider_configured: data.provider_configured,
    provider_missing: data.provider_missing || [],
    max_keywords: data.max_keywords || 10,
    timezone: data.timezone || 'Asia/Shanghai',
    realtime_interval_minutes: data.realtime_interval_minutes || 10,
    daily_hour: data.daily_hour ?? 3,
    weekly_day_of_week: data.weekly_day_of_week || 'mon',
    last_teacher_run_at: data.last_teacher_run_at || '',
    last_student_run_at: data.last_student_run_at || ''
  }
  form.enabled = !!data.enabled
  form.frequency = data.frequency || 'daily'
  form.teacher_keywords = [...(data.teacher_keywords || [])]
  form.student_keywords = [...(data.student_keywords || [])]
}

const frequencyHint = computed(() => {
  const timezone = meta.value.timezone || 'Asia/Shanghai'
  if (form.frequency === 'realtime') {
    return `每隔 ${meta.value.realtime_interval_minutes || 10} 分钟执行一次 · 时区 ${timezone}`
  }
  const hour = pad(meta.value.daily_hour ?? 3)
  if (form.frequency === 'weekly') {
    return `每周${WEEKDAY_LABELS[meta.value.weekly_day_of_week] || '一'} ${hour}:00 执行 · 时区 ${timezone}`
  }
  return `每天 ${hour}:00 执行 · 时区 ${timezone}`
})

const activeRuns = computed(() =>
  (status.value?.last_runs || []).filter((run) => run.status === 'queued' || run.status === 'running')
)

const canRun = computed(() => providerConfigured.value && !triggering.value)

const schedulePill = computed(() => {
  const current = status.value
  if (!current || !current.enabled) return { cls: 'pill--outline', text: '已停用' }
  if (!current.scheduler_running) return { cls: 'pill--seal', text: '调度器未运行' }
  if (!current.job_scheduled) return { cls: 'pill--warning', text: '未排程' }
  return { cls: 'pill--success', text: '运行中' }
})

const nextRunText = computed(() => {
  const current = status.value
  if (!current) return '—'
  if (!current.enabled) return '发现比赛已停用'
  if (current.next_run_at) return formatTime(current.next_run_at)
  return '暂未排程'
})

const activeRunText = computed(() => {
  if (!activeRuns.value.length) return '空闲'
  const names = [...new Set(activeRuns.value.map((run) => (run.audience === 'student' ? '学生' : '教师')))]
  const running = activeRuns.value.some((run) => run.status === 'running')
  return `${running ? '正在搜索' : '排队等待'}${names.join('、')}赛事`
})

const lastRunText = (audience) => {
  const latest = (status.value?.last_runs || []).find((run) => run.audience === audience)
  if (latest) return formatTime(latest.finished_at || latest.started_at || latest.created_at)
  const fallback =
    audience === 'teacher' ? meta.value.last_teacher_run_at : meta.value.last_student_run_at
  return fallback ? formatTime(fallback) : ''
}

const loadStatus = async (silent = false) => {
  if (!silent) statusLoading.value = true
  try {
    status.value = await autoSearchApi.status()
    return true
  } catch (e) {
    return false
  } finally {
    if (!silent) statusLoading.value = false
  }
}

let pollTimer = null
let pollCount = 0

const stopPolling = () => {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

const startPolling = () => {
  stopPolling()
  pollCount = 0
  pollTimer = setInterval(async () => {
    pollCount += 1
    const ok = await loadStatus(true)
    if (!ok) {
      stopPolling()
      return
    }
    if (!activeRuns.value.length) {
      stopPolling()
      ElMessage.success('搜索任务已完成，可前往「优选赛事」查看结果')
    } else if (pollCount >= 40) {
      stopPolling()
    }
  }, 3000)
}

const loadAll = async () => {
  loading.value = true
  try {
    const [configData, statusData] = await Promise.all([autoSearchApi.config(), autoSearchApi.status()])
    applyConfig(configData)
    status.value = statusData
    if (activeRuns.value.length) startPolling()
  } finally {
    loading.value = false
  }
}

const addKeyword = (group) => {
  const raw = (drafts[group.audience] || '').trim()
  if (!raw) return
  const list = form[group.field]
  const parts = raw
    .split(/[,，、;；\n]+/)
    .map((item) => item.trim())
    .filter(Boolean)
  let added = 0
  for (const keyword of parts) {
    if (list.length >= maxKeywords.value) break
    if (list.includes(keyword)) continue
    list.push(keyword)
    added += 1
  }
  drafts[group.audience] = ''
  if (!added) ElMessage.warning('关键词已存在或已达到数量上限')
}

const removeKeyword = (field, index) => {
  form[field].splice(index, 1)
}

const saveConfig = async () => {
  saving.value = true
  try {
    const data = await autoSearchApi.updateConfig({
      enabled: form.enabled,
      frequency: form.frequency,
      teacher_keywords: form.teacher_keywords,
      student_keywords: form.student_keywords
    })
    applyConfig(data)
    await loadStatus(true)
    ElMessage.success('配置已保存，定时任务已按新设置生效')
  } finally {
    saving.value = false
  }
}

const resetForm = async () => {
  const data = await autoSearchApi.config()
  applyConfig(data)
  ElMessage.info('已撤销未保存的修改')
}

const triggerRun = async (audience) => {
  if (!providerConfigured.value) {
    ElMessage.warning('搜索数据源未配置，请先补齐后端搜索配置')
    return
  }
  if (runRange.type === 'custom' && (!runRange.start_date || !runRange.end_date)) {
    ElMessage.warning('请选择自定义时间范围的起止日期')
    return
  }
  triggering.value = true
  try {
    const payload = { audience, time_range: runRange.type }
    if (runRange.type === 'custom') {
      payload.start_date = runRange.start_date
      payload.end_date = runRange.end_date
    }
    await autoSearchApi.run(payload)
    const label = audience === 'both' ? '教师与学生' : audience === 'student' ? '学生' : '教师'
    ElMessage.success(`已提交${label}赛事搜索任务，后台执行中`)
    const ok = await loadStatus(true)
    if (!ok) return
    if (activeRuns.value.length) {
      startPolling()
    } else {
      ElMessage.success('搜索已完成，可前往「优选赛事」查看结果')
    }
  } finally {
    triggering.value = false
  }
}

const goRecommended = () => {
  router.push('/recommended')
}

onMounted(loadAll)
onBeforeUnmount(stopPolling)
</script>

<style scoped>
.auto-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 360px;
  gap: 16px;
  align-items: start;
}

.auto-main,
.auto-side {
  display: flex;
  flex-direction: column;
  gap: 16px;
  min-width: 0;
}

.auto-side {
  position: sticky;
  top: 12px;
}

.run-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
  padding: 10px 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--card-raised);
}

.run-bar__label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-soft);
}

.run-bar__hint {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.source-alert__body {
  margin-top: 4px;
  font-size: 12.5px;
  line-height: 1.7;
}

.switch-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--el-fill-color-lighter);
}

.switch-row__title {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}

.switch-row__desc {
  margin-top: 2px;
  font-size: 12px;
  color: var(--ink-muted);
}

.config-block {
  margin-top: 20px;
}

.config-block__label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-soft);
  letter-spacing: 0.02em;
}

.keyword-block__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.keyword-block__head .config-block__label {
  margin-bottom: 0;
}

.keyword-block__count {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.keyword-editor {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  padding: 8px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--card-raised);
}

.keyword-editor__input {
  width: 188px;
}

.keyword-tag {
  --el-tag-bg-color: var(--tint-indigo);
  --el-tag-border-color: transparent;
  --el-tag-text-color: var(--indigo);
}

.config-actions {
  display: flex;
  gap: 10px;
  margin-top: 22px;
  padding-top: 16px;
  border-top: 1px solid var(--line);
}

.status-source {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.status-source__label {
  font-size: 12px;
  color: var(--ink-muted);
}

.status-source__name {
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}

.status-list {
  margin-top: 16px;
}

.last-run {
  display: block;
}

.status-stats {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-top: 16px;
}

.status-stat {
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--el-fill-color-lighter);
}

.status-stat__label {
  display: block;
  font-size: 12px;
  color: var(--ink-muted);
}

.status-stat__value {
  display: block;
  margin: 2px 0;
  font-family: var(--font-serif);
  font-size: 24px;
  font-weight: 700;
  line-height: 1.2;
  color: var(--ink);
}

.status-stat__sub {
  display: block;
  font-size: 11.5px;
  color: var(--ink-muted);
}

.status-link {
  width: 100%;
  margin-top: 16px;
}

@media (max-width: 1040px) {
  .auto-layout {
    grid-template-columns: 1fr;
  }
  .auto-side {
    position: static;
  }
}
</style>
