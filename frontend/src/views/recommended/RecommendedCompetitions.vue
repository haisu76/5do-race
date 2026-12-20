<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Recommendations</p>
        <h1 class="page-title">
          优选赛事
          <span class="page-title__count">{{ list.length }} 条</span>
        </h1>
        <p class="page-subtitle">
          {{ isAdmin ? '已参赛或重点考虑参赛的赛事：汇总赛事线索，可将合适的条目一键转入正式赛事' : '已参赛或重点考虑参赛的赛事线索，供备赛参考' }}
        </p>
      </div>
      <div class="page-actions">
        <el-button :icon="Medal" @click="goOfficial">正式赛事</el-button>
        <el-button :icon="Refresh" :loading="loading" @click="reloadAll">刷新</el-button>
        <el-button type="primary" :icon="Search" @click="openSearch">搜索比赛</el-button>
      </div>
    </div>

    <el-tabs v-model="audience" class="audience-tabs">
      <el-tab-pane name="teacher" label="教师赛事" />
      <el-tab-pane name="student" label="学生赛事" />
    </el-tabs>

    <div class="toolbar">
      <el-input
        v-model="filters.keyword"
        placeholder="搜索比赛名称 / 主办方"
        clearable
        style="width: 280px"
        @keyup.enter="loadList"
      />
      <el-select v-model="filters.type" placeholder="全部类型" clearable style="width: 150px">
        <el-option v-for="t in TYPES" :key="t" :label="t" :value="t" />
      </el-select>
      <el-button type="primary" @click="loadList">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>
    </div>

    <div v-if="!loading && !list.length" class="panel">
      <div class="empty-state">
        <div class="empty-state__mark"><el-icon><Promotion /></el-icon></div>
        <p class="empty-state__title">暂无{{ audienceLabel }}赛事线索</p>
        <p class="empty-state__desc">
          {{
            isAdmin
              ? '在「发现比赛」中配置关键词并执行搜索，检索结果会汇总到这里。'
              : '管理员发起发现比赛后，优选赛事线索会显示在这里。'
          }}
        </p>
        <el-button
          v-if="isAdmin"
          type="primary"
          :icon="Search"
          class="empty-state__action"
          @click="goAutoSearch"
        >
          前往发现比赛
        </el-button>
      </div>
    </div>

    <div v-else v-loading="loading" class="card-grid">
      <article
        v-for="row in list"
        :key="row.id"
        class="record-card"
        :style="{ '--card-accent': cardAccent(row) }"
      >
        <div class="record-card__head">
          <span v-if="row.is_promoted" class="pill pill--success">
            <span class="pill__dot" />已转入
          </span>
          <span v-else-if="!row.is_read" class="pill pill--seal">
            <span class="pill__dot" />新收录
          </span>
          <span v-if="row.is_past_reference" class="pill pill--warning">
            <span class="pill__dot" />往届参考
          </span>
          <span v-if="row.level" class="pill pill--indigo">{{ row.level }}</span>
          <span v-if="row.type" class="pill pill--brass">{{ row.type }}</span>
        </div>

        <h3 class="record-card__title">{{ row.title }}</h3>

        <div v-if="row.suitability" class="record-card__assess" :class="suitabilityCls(row.suitability)">
          <el-icon><Aim /></el-icon>
          <span>{{ assessLine(row) }}</span>
        </div>
        <div v-if="row.assessment_basis" class="record-card__basis">
          研判依据：{{ row.assessment_basis }}
        </div>

        <div v-if="row.organizer" class="record-card__meta">
          <el-icon><OfficeBuilding /></el-icon>
          <span>{{ row.organizer }}</span>
        </div>
        <div v-if="row.deadline" class="record-card__meta">
          <el-icon><Calendar /></el-icon>
          <span>报名截止 {{ row.deadline }}</span>
        </div>
        <div v-if="row.description" class="record-card__desc">{{ row.description }}</div>

        <div class="record-card__foot">
          <span class="source">来源 · {{ row.source || '未标注' }}</span>
          <div class="record-card__actions">
            <el-button
              v-if="isAdmin && !row.is_promoted"
              size="small"
              type="primary"
              plain
              :disabled="row.is_past_reference"
              :loading="promotingId === row.id"
              @click="promote(row)"
            >
              {{ row.is_past_reference ? '往届参考 · 不可报名' : '转入正式赛事' }}
            </el-button>
            <el-button v-else-if="isAdmin" size="small" disabled>已转入正式赛事</el-button>
            <el-button
              v-if="!row.is_read && !row.is_promoted"
              size="small"
              link
              type="primary"
              @click="markRead(row)"
            >
              标为已读
            </el-button>
            <el-button size="small" link type="primary" @click="viewDetail(row)">详情</el-button>
            <el-button size="small" link type="danger" @click="onDelete(row)">删除</el-button>
          </div>
        </div>
      </article>
    </div>

    <section v-if="isAdmin" class="panel runs-panel">
      <div class="panel__head">
        <h2 class="panel__title">最近搜索批次</h2>
        <el-button size="small" link type="primary" :loading="runsLoading" @click="loadRuns">
          刷新
        </el-button>
      </div>
      <div class="panel__body panel__body--flush">
        <el-table v-loading="runsLoading" :data="runs" size="small">
          <el-table-column label="时间" width="150">
            <template #default="{ row }">
              <span class="mono-num">
                {{ formatTime(row.finished_at || row.started_at || row.created_at) || '—' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="对象" width="76">
            <template #default="{ row }">{{ audienceText(row.audience) }}</template>
          </el-table-column>
          <el-table-column label="触发方式" width="88">
            <template #default="{ row }">{{ triggerLabel(row.trigger) }}</template>
          </el-table-column>
          <el-table-column label="状态" width="88">
            <template #default="{ row }">
              <span class="pill" :class="runStatus(row.status).cls">
                <span class="pill__dot" />{{ runStatus(row.status).text }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="新增 / 重复" width="112" align="center">
            <template #default="{ row }">
              <span class="mono-num">{{ row.total_saved }} / {{ row.total_duplicated }}</span>
            </template>
          </el-table-column>
          <el-table-column label="失败原因" min-width="200" show-overflow-tooltip>
            <template #default="{ row }">
              <span v-if="row.error" class="run-error">{{ row.error }}</span>
              <span v-else class="text-muted">—</span>
            </template>
          </el-table-column>
          <template #empty>
            <div class="empty-state runs-empty">
              <p class="empty-state__title">暂无搜索批次</p>
              <p class="empty-state__desc">触发发现比赛后，这里会记录每批次的时间、触发方式与新增数量。</p>
            </div>
          </template>
        </el-table>
      </div>
    </section>

    <!-- 搜索弹窗 -->
    <el-dialog v-model="showSearchDialog" title="搜索比赛" width="520px">
      <p class="dialog-desc">输入关键词后，系统会检索并归档相关赛事线索。</p>
      <el-form label-position="top">
        <el-form-item label="适用对象">
          <el-radio-group v-model="searchForm.audience">
            <el-radio value="teacher">教师赛事</el-radio>
            <el-radio value="student">学生赛事</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input
            v-model="searchForm.keyword"
            placeholder="如：人工智能、物联网、CTF"
            @keyup.enter="doSearch"
          />
        </el-form-item>
        <el-form-item label="时间范围">
          <TimeRangeFilter v-model="searchForm.range" />
          <p class="field-tip">
            按报名截止时间筛选，没有截止时间时按比赛日期；未识别到日期的条目不会出现在结果中。
          </p>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showSearchDialog = false">取消</el-button>
        <el-button type="primary" :loading="searching" @click="doSearch">开始搜索</el-button>
      </template>
    </el-dialog>

    <!-- 详情对话框 -->
    <el-dialog v-model="detailVisible" width="620px">
      <template #header>
        <div>
          <p class="eyebrow" style="margin-bottom: 4px">Competition</p>
          <h3 class="dialog-title">{{ detailItem?.title }}</h3>
        </div>
      </template>
      <el-descriptions :column="1" border>
        <el-descriptions-item label="主办方">{{ detailItem?.organizer || '—' }}</el-descriptions-item>
        <el-descriptions-item label="级别">{{ detailItem?.level || '—' }}</el-descriptions-item>
        <el-descriptions-item label="研判结论">
          <span :class="['assess-tag', suitabilityCls(detailItem?.suitability)]">
            {{ detailItem?.suitability || '—' }}
          </span>
          <span v-if="detailItem?.track_info"> · {{ detailItem.track_info }}</span>
          <span v-if="detailItem?.edition"> · {{ detailItem.edition }}</span>
        </el-descriptions-item>
        <el-descriptions-item label="最近一届年份">{{ detailItem?.edition_year || '—' }}</el-descriptions-item>
        <el-descriptions-item label="适用对象匹配">{{ detailItem?.audience_fit || '—' }}</el-descriptions-item>
        <el-descriptions-item label="往届参考">
          {{ detailItem?.is_past_reference ? '是（往届信息，不可直接报名）' : '否' }}
        </el-descriptions-item>
        <el-descriptions-item label="研判依据">{{ detailItem?.assessment_basis || '—' }}</el-descriptions-item>
        <el-descriptions-item label="类型">{{ detailItem?.type || '—' }}</el-descriptions-item>
        <el-descriptions-item label="报名截止">{{ detailItem?.deadline || '—' }}</el-descriptions-item>
        <el-descriptions-item label="来源">{{ detailItem?.source || '—' }}</el-descriptions-item>
        <el-descriptions-item label="入库状态">
          {{ detailItem?.is_promoted ? '已转入正式赛事' : '未转入' }}
        </el-descriptions-item>
        <el-descriptions-item label="官网链接">
          <a v-if="detailItem?.official_url" :href="detailItem.official_url" target="_blank" class="link">
            {{ detailItem.official_url }}
          </a>
          <span v-else>—</span>
        </el-descriptions-item>
        <el-descriptions-item label="描述">{{ detailItem?.description || '—' }}</el-descriptions-item>
      </el-descriptions>
      <template #footer>
        <el-button @click="detailVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, Promotion, OfficeBuilding, Calendar, Refresh, Aim, Medal } from '@element-plus/icons-vue'
import { recommendedApi, autoSearchApi } from '@/api'
import { useUserStore } from '@/store/user'
import TimeRangeFilter from '@/components/TimeRangeFilter.vue'

const TYPES = ['CTF', '对抗赛', '实践赛', '作品赛', '创新赛']

const RUN_STATUS_MAP = {
  queued: { text: '排队中', cls: 'pill--outline' },
  running: { text: '执行中', cls: 'pill--indigo' },
  success: { text: '成功', cls: 'pill--success' },
  engine_degraded: { text: '引擎异常', cls: 'pill--warning' },
  failed: { text: '失败', cls: 'pill--seal' },
  skipped: { text: '跳过', cls: 'pill--warning' }
}

const router = useRouter()
const userStore = useUserStore()
const isAdmin = computed(() => userStore.isAdmin)

const audience = ref('teacher')
const list = ref([])
const loading = ref(false)
const filters = reactive({ keyword: '', type: '' })
const showSearchDialog = ref(false)
const searchForm = reactive({
  keyword: '',
  audience: 'teacher',
  range: { type: 'one_year', start_date: '', end_date: '' }
})
const searching = ref(false)
const detailVisible = ref(false)
const detailItem = ref(null)
const promotingId = ref(null)

const runs = ref([])
const runsLoading = ref(false)

const audienceLabel = computed(() => (audience.value === 'student' ? '学生' : '教师'))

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

const loadList = async () => {
  loading.value = true
  try {
    list.value = await recommendedApi.list({
      audience: audience.value,
      keyword: filters.keyword || undefined,
      type: filters.type || undefined
    })
  } finally {
    loading.value = false
  }
}

const loadRuns = async () => {
  if (!isAdmin.value) return
  runsLoading.value = true
  try {
    runs.value = await autoSearchApi.runs({ limit: 10 })
  } finally {
    runsLoading.value = false
  }
}

const reloadAll = async () => {
  await Promise.all([loadList(), loadRuns()])
}

watch(audience, loadList)

const resetFilters = () => {
  filters.keyword = ''
  filters.type = ''
  loadList()
}

const openSearch = () => {
  searchForm.audience = audience.value
  showSearchDialog.value = true
}

const doSearch = async () => {
  if (!searchForm.keyword.trim()) {
    ElMessage.warning('请输入关键词')
    return
  }
  const { type: timeRange, start_date, end_date } = searchForm.range
  if (timeRange === 'custom' && (!start_date || !end_date)) {
    ElMessage.warning('请选择自定义时间范围的起止日期')
    return
  }
  const payload = {
    keyword: searchForm.keyword.trim(),
    audience: searchForm.audience,
    time_range: timeRange
  }
  if (timeRange === 'custom') {
    payload.start_date = start_date
    payload.end_date = end_date
  }
  searching.value = true
  try {
    const results = await recommendedApi.search(payload)
    if (results.length) {
      ElMessage.success(`搜索到 ${results.length} 条比赛`)
    } else {
      ElMessage.warning('所选时间范围内没有检索到比赛，可调整时间范围后重试')
    }
    showSearchDialog.value = false
    if (audience.value !== searchForm.audience) {
      audience.value = searchForm.audience
    } else {
      loadList()
    }
  } finally {
    searching.value = false
  }
}

const promote = async (row) => {
  if (row.is_promoted || promotingId.value) return
  if (row.is_past_reference) {
    ElMessage.warning('往届参考条目不能直接报名，请先找到最新一届的报名/通知')
    return
  }
  promotingId.value = row.id
  try {
    const result = await recommendedApi.promote(row.id)
    row.is_promoted = true
    row.is_read = true
    row.competition_id = result?.recommended?.competition_id ?? row.competition_id
    // 先给出成功反馈，避免后续列表刷新失败把提示吞掉
    ElMessage.success(`已转入正式赛事：${result?.competition?.title || row.title}`)
    try {
      await loadList()
    } catch (error) {
      ElMessage.warning('已转入成功，但列表刷新失败，请手动刷新页面')
    }
  } catch (error) {
    // 具体错误（401/400/403）已由请求拦截器统一提示
  } finally {
    promotingId.value = null
  }
}

const markRead = async (row) => {
  await recommendedApi.update(row.id, { is_read: true })
  row.is_read = true
}

const viewDetail = (row) => {
  detailItem.value = row
  detailVisible.value = true
}

const onDelete = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除「${row.title}」？`, '提示', { type: 'warning' })
    await recommendedApi.remove(row.id)
    ElMessage.success('已删除')
    loadList()
  } catch (e) {}
}

const goAutoSearch = () => {
  router.push('/auto-search')
}

const goOfficial = () => {
  router.push('/official-competitions')
}

const cardAccent = (row) => {
  if (row.is_promoted) return 'var(--success)'
  return row.is_read ? 'var(--line-strong)' : 'var(--seal)'
}

const runStatus = (value) => RUN_STATUS_MAP[value] || { text: value || '未知', cls: 'pill--outline' }

const triggerLabel = (value) => {
  if (value === 'scheduled') return '定时'
  if (value === 'manual') return '手动'
  return value || '—'
}

const audienceText = (value) => (value === 'student' ? '学生' : '教师')

const suitabilityCls = (value) => {
  if (value === '适合高校') return 'is-suitable'
  if (value === '不适合高校') return 'is-unsuitable'
  return 'is-review'
}

const assessLine = (row) => {
  const parts = [row.suitability, row.track_info, row.edition, row.edition_year ? `${row.edition_year} 年` : '']
  const text = parts.filter(Boolean).join(' · ')
  return row.is_past_reference ? `${text}（往届参考，不可报名）` : text
}

onMounted(() => {
  loadList()
  loadRuns()
})
</script>

<style scoped>
.audience-tabs {
  margin-top: -6px;
}

.audience-tabs :deep(.el-tabs__header) {
  margin-bottom: 14px;
}

.source {
  font-size: 11px;
  letter-spacing: 0.04em;
  color: var(--ink-muted);
}

.record-card__foot {
  flex-wrap: wrap;
  row-gap: 8px;
}

.record-card__actions {
  flex-wrap: wrap;
  justify-content: flex-end;
}

.runs-panel {
  margin-top: 18px;
}

.runs-empty {
  padding: 28px 16px;
}

.run-error {
  font-size: 12px;
  color: var(--seal);
  word-break: break-all;
}

.dialog-desc {
  margin-bottom: 16px;
  font-size: 13px;
  color: var(--ink-muted);
}

.dialog-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 18px;
  font-weight: 600;
  line-height: 1.4;
}

.link {
  color: var(--indigo);
  word-break: break-all;
}

.record-card__assess {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 8px;
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.02em;
}

.record-card__assess.is-suitable {
  color: var(--success);
}

.record-card__assess.is-review {
  color: var(--warning, #b7791f);
}

.record-card__assess.is-unsuitable {
  color: var(--seal);
}

.record-card__basis {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.55;
  color: var(--ink-muted);
}

.assess-tag.is-suitable {
  color: var(--success);
  font-weight: 600;
}

.assess-tag.is-review {
  color: var(--warning, #b7791f);
  font-weight: 600;
}

.assess-tag.is-unsuitable {
  color: var(--seal);
  font-weight: 600;
}

.link:hover {
  text-decoration: underline;
}
</style>
