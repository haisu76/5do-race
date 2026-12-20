<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Competition Pool</p>
        <h1 class="page-title">
          备选赛事
          <span class="page-title__count">{{ meta.total }} 项赛事</span>
        </h1>
        <p class="page-subtitle">{{ meta.source_note }}</p>
      </div>
      <div class="page-actions">
        <el-button :icon="Refresh" :loading="loading" @click="reload">刷新</el-button>
      </div>
    </div>

    <el-tabs v-model="activeTab" class="library-tabs" @tab-change="onTabChange">
      <el-tab-pane name="competitions" :label="`赛事（${meta.total}）`" />
      <el-tab-pane name="topics" :label="`2026 挑战杯赛题（${meta.topic_total}）`" />
    </el-tabs>

    <!-- 赛事列表 -->
    <template v-if="activeTab === 'competitions'">
      <div class="toolbar">
        <el-input
          v-model="filters.keyword"
          placeholder="搜索赛事名称 / 主办方 / 赛道 / 奖项"
          clearable
          style="width: 300px"
          @keyup.enter="applyFilters"
          @clear="applyFilters"
        />
        <el-select v-model="filters.category" placeholder="全部类别" clearable style="width: 208px" @change="applyFilters">
          <el-option
            v-for="c in meta.categories"
            :key="c.value"
            :label="`${c.label}（${c.count}）`"
            :value="c.value"
          />
        </el-select>
        <el-select v-model="filters.year" placeholder="全部年份" clearable style="width: 148px" @change="applyFilters">
          <el-option v-for="y in meta.years" :key="y.year" :label="`${y.year} 年（${y.count}）`" :value="y.year" />
        </el-select>
        <el-select v-model="filters.verify_status" placeholder="全部查证状态" clearable style="width: 148px" @change="applyFilters">
          <el-option v-for="s in meta.statuses" :key="s.value" :label="`${s.label}（${s.count}）`" :value="s.value" />
        </el-select>
        <el-select v-model="filters.sort" style="width: 132px" @change="applyFilters">
          <el-option label="原表顺序" value="default" />
          <el-option label="按名称排序" value="name" />
        </el-select>
        <el-button type="primary" @click="applyFilters">查询</el-button>
        <el-button @click="resetFilters">重置</el-button>
        <span class="toolbar__spacer" />
        <el-checkbox
          v-model="pageAllSelected"
          :disabled="!selectableIds.length"
          class="toolbar__pickall"
        >
          全选本页
        </el-checkbox>
        <el-button
          type="primary"
          plain
          :disabled="!selectedIds.length"
          :loading="batchTransferring"
          @click="transferSelected"
        >
          一键转入优选赛事{{ selectedIds.length ? `（${selectedIds.length}）` : '' }}
        </el-button>
        <el-button
          :disabled="!selectedIds.length"
          :loading="batchOfficialTransferring"
          @click="transferOfficialSelected"
        >
          直接转入正式赛事{{ selectedIds.length ? `（${selectedIds.length}）` : '' }}
        </el-button>
        <span class="result-count">共 {{ total }} 条</span>
      </div>

      <div v-loading="loading" class="library-list">
        <article v-for="item in list" :key="item.id" class="lib-card">
          <div class="lib-card__head">
            <el-checkbox
              class="lib-card__pick"
              :model-value="selectedIds.includes(item.id)"
              :disabled="!!item.recommended_id"
              :title="item.recommended_id ? '已转入优选赛事' : '选择后可批量转入优选赛事或直接转入正式赛事'"
              @change="toggleSelect(item.id)"
            />
            <h3 class="lib-card__title">{{ item.name }}</h3>
            <div class="lib-card__tags">
              <span v-if="item.recommended_id" class="pill pill--success">
                <span class="pill__dot" />已转入
              </span>
              <span class="pill" :class="categoryCls(item.category)">{{ item.category_label }}</span>
              <span class="pill" :class="statusCls(item.verify_status)">
                <span class="pill__dot" />{{ item.verify_status }}
              </span>
              <span v-if="yearText(item)" class="pill pill--outline">{{ yearText(item) }}</span>
            </div>
          </div>

          <div class="lib-card__fields" :class="{ 'is-expanded': expanded[item.id] }">
            <div v-for="field in fieldsOf(item)" :key="field.label" class="lib-field">
              <span class="lib-field__label">{{ field.label }}</span>
              <p class="lib-field__text">{{ field.value }}</p>
            </div>
          </div>

          <div class="lib-card__foot">
            <div class="lib-card__source">
              <template v-if="urlsOf(item).length">
                <a v-for="url in urlsOf(item)" :key="url" :href="url" target="_blank" rel="noopener" class="lib-link">
                  {{ hostOf(url) }}
                </a>
              </template>
              <span v-else class="text-muted">未标注来源链接</span>
            </div>
            <div class="lib-card__actions">
              <span v-if="item.source_sheet" class="lib-card__origin">原表 · {{ item.source_sheet }} 第 {{ item.source_row }} 行</span>
              <el-button
                v-if="!item.recommended_id"
                size="small"
                type="primary"
                plain
                :loading="transferringId === item.id"
                @click="transferOne(item)"
              >
                一键转入优选赛事
              </el-button>
              <el-button
                v-if="!item.recommended_id"
                size="small"
                :loading="officialTransferringId === item.id"
                @click="transferOfficialOne(item)"
              >
                直接转入正式赛事
              </el-button>
              <el-button link type="primary" @click="toggleExpand(item.id)">
                {{ expanded[item.id] ? '收起' : '展开全部' }}
              </el-button>
            </div>
          </div>
        </article>

        <div v-if="!loading && !list.length" class="panel">
          <div class="empty-state">
            <div class="empty-state__mark"><el-icon><Files /></el-icon></div>
            <p class="empty-state__title">没有符合条件的赛事</p>
            <p class="empty-state__desc">调整关键词、类别或年份后再试。</p>
            <el-button class="empty-state__action" @click="resetFilters">重置筛选</el-button>
          </div>
        </div>
      </div>

      <el-pagination
        v-if="total > 0"
        class="library-pager"
        background
        layout="total, sizes, prev, pager, next, jumper"
        :current-page="page"
        :page-size="pageSize"
        :page-sizes="[10, 20, 50, 100]"
        :total="total"
        @current-change="onPageChange"
        @size-change="onSizeChange"
      />
    </template>

    <!-- 2026 挑战杯赛题 -->
    <template v-else>
      <div class="toolbar">
        <el-input
          v-model="topicFilters.keyword"
          placeholder="搜索赛题名称 / 发榜单位"
          clearable
          style="width: 300px"
          @keyup.enter="applyTopicFilters"
          @clear="applyTopicFilters"
        />
        <el-select
          v-model="topicFilters.field"
          placeholder="全部领域"
          clearable
          style="width: 200px"
          @change="applyTopicFilters"
        >
          <el-option v-for="f in topicFields" :key="f.value" :label="`${f.value}（${f.count}）`" :value="f.value" />
        </el-select>
        <el-button type="primary" @click="applyTopicFilters">查询</el-button>
        <el-button @click="resetTopicFilters">重置</el-button>
        <span class="toolbar__spacer" />
        <span class="result-count">共 {{ topicTotal }} 条</span>
      </div>

      <div class="table-card">
        <el-table v-loading="topicLoading" :data="topics" size="small">
          <el-table-column label="序号" width="64" align="center">
            <template #default="{ row }">
              <span class="mono-num">{{ row.seq ?? '—' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="领域" width="150">
            <template #default="{ row }">{{ row.field || '—' }}</template>
          </el-table-column>
          <el-table-column prop="issuer" label="发榜单位" min-width="220" show-overflow-tooltip />
          <el-table-column prop="title" label="赛题名称" min-width="320" />
          <template #empty>
            <div class="empty-state">
              <p class="empty-state__title">没有符合条件的赛题</p>
              <p class="empty-state__desc">调整关键词或领域后再试。</p>
            </div>
          </template>
        </el-table>
      </div>

      <el-pagination
        v-if="topicTotal > 0"
        class="library-pager"
        background
        layout="total, sizes, prev, pager, next, jumper"
        :current-page="topicPage"
        :page-size="topicPageSize"
        :page-sizes="[10, 20, 50, 100]"
        :total="topicTotal"
        @current-change="onTopicPageChange"
        @size-change="onTopicSizeChange"
      />
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { Refresh, Files } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { competitionLibraryApi } from '@/api'

const activeTab = ref('competitions')

const meta = reactive({
  total: 0,
  categories: [],
  years: [],
  statuses: [],
  topic_total: 0,
  source_note: '面向学生的人工智能竞赛汇总表（2025—2026）'
})

const list = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)
const expanded = reactive({})
const filters = reactive({
  keyword: '',
  category: '',
  year: '',
  verify_status: '',
  sort: 'default'
})

// 一键转入优选赛事：已转入的条目不可再次选择，转入后由后端记录关联 id
const selectedIds = ref([])
const transferringId = ref(null)
const batchTransferring = ref(false)
// 直接转入正式赛事：把备选条目直接写成正式比赛记录（来源标注备选赛事）
const officialTransferringId = ref(null)
const batchOfficialTransferring = ref(false)

const selectableIds = computed(() =>
  list.value.filter((item) => !item.recommended_id).map((item) => item.id)
)

const pageAllSelected = computed({
  get: () =>
    selectableIds.value.length > 0 &&
    selectableIds.value.every((id) => selectedIds.value.includes(id)),
  set: (checked) => {
    selectedIds.value = checked ? [...selectableIds.value] : []
  }
})

const topics = ref([])
const topicTotal = ref(0)
const topicPage = ref(1)
const topicPageSize = ref(20)
const topicLoading = ref(false)
const topicFields = ref([])
const topicFilters = reactive({ keyword: '', field: '' })

const CATEGORY_CLASS = {
  edu_national: 'pill--seal',
  enterprise: 'pill--indigo',
  international: 'pill--brass',
  industry: 'pill--outline',
  pending: 'pill--warning'
}

const categoryCls = (value) => CATEGORY_CLASS[value] || 'pill--outline'

const statusCls = (value) => {
  if (value === '已查证') return 'pill--success'
  if (value === '备查') return 'pill--outline'
  return 'pill--warning'
}

const yearText = (item) => {
  if (!item.start_year) return ''
  if (!item.end_year || item.end_year === item.start_year) return `${item.start_year} 年`
  return `${item.start_year}–${item.end_year} 年`
}

const fieldsOf = (item) => {
  const fields = [
    { label: '主办 / 承办', value: item.organizer },
    { label: '面向对象', value: item.target_audience },
    { label: '周期与最新届次', value: item.schedule },
    { label: 'AI 相关赛道', value: item.ai_track },
    { label: '奖金 / 奖项', value: item.awards },
    { label: '说明', value: item.notes }
  ]
  return fields.filter((field) => field.value && field.value.trim()).map((field) => ({
    ...field,
    value: field.value.replace(/\*\*/g, '')
  }))
}

const urlsOf = (item) => (item.source_urls ? item.source_urls.split('\n').filter(Boolean) : [])

const hostOf = (url) => {
  try {
    const parsed = new URL(url)
    return parsed.hostname + (parsed.pathname !== '/' ? parsed.pathname : '')
  } catch (e) {
    return url
  }
}

const toggleExpand = (id) => {
  expanded[id] = !expanded[id]
}

const toggleSelect = (id) => {
  if (selectedIds.value.includes(id)) {
    selectedIds.value = selectedIds.value.filter((value) => value !== id)
  } else {
    selectedIds.value = [...selectedIds.value, id]
  }
}

const submitTransfer = async (ids) => {
  const data = await competitionLibraryApi.transfer(ids)
  const done = data.transferred.length
  const skipped = data.skipped.length
  if (done) ElMessage.success(`已转入优选赛事 ${done} 条`)
  if (skipped) ElMessage.warning(`跳过 ${skipped} 条：${data.skipped[0].reason}`)
  selectedIds.value = []
  await loadList()
}

const transferOne = async (item) => {
  if (item.recommended_id || transferringId.value) return
  transferringId.value = item.id
  try {
    await submitTransfer([item.id])
  } finally {
    transferringId.value = null
  }
}

const transferSelected = async () => {
  if (!selectedIds.value.length || batchTransferring.value) return
  batchTransferring.value = true
  try {
    await submitTransfer([...selectedIds.value])
  } finally {
    batchTransferring.value = false
  }
}

const submitOfficialTransfer = async (ids) => {
  const data = await competitionLibraryApi.transferOfficial(ids)
  const done = data.transferred.length
  const skipped = data.skipped.length
  if (done) ElMessage.success(`已直接转入正式赛事 ${done} 条`)
  if (skipped) ElMessage.warning(`跳过 ${skipped} 条：${data.skipped[0].reason}`)
  selectedIds.value = []
  await loadList()
}

const transferOfficialOne = async (item) => {
  if (item.recommended_id || officialTransferringId.value) return
  officialTransferringId.value = item.id
  try {
    await submitOfficialTransfer([item.id])
  } finally {
    officialTransferringId.value = null
  }
}

const transferOfficialSelected = async () => {
  if (!selectedIds.value.length || batchOfficialTransferring.value) return
  batchOfficialTransferring.value = true
  try {
    await submitOfficialTransfer([...selectedIds.value])
  } finally {
    batchOfficialTransferring.value = false
  }
}

const loadMeta = async () => {
  const data = await competitionLibraryApi.meta()
  Object.assign(meta, data)
}

const loadList = async () => {
  loading.value = true
  try {
    const data = await competitionLibraryApi.list({
      keyword: filters.keyword || undefined,
      category: filters.category || undefined,
      year: filters.year || undefined,
      verify_status: filters.verify_status || undefined,
      sort: filters.sort,
      page: page.value,
      page_size: pageSize.value
    })
    list.value = data.items
    total.value = data.total
    selectedIds.value = selectedIds.value.filter((id) => selectableIds.value.includes(id))
  } finally {
    loading.value = false
  }
}

const loadTopics = async () => {
  topicLoading.value = true
  try {
    const data = await competitionLibraryApi.challengeTopics({
      keyword: topicFilters.keyword || undefined,
      field: topicFilters.field || undefined,
      page: topicPage.value,
      page_size: topicPageSize.value
    })
    topics.value = data.items
    topicTotal.value = data.total
  } finally {
    topicLoading.value = false
  }
}

const loadTopicFields = async () => {
  topicFields.value = await competitionLibraryApi.challengeTopicFields()
}

const applyFilters = () => {
  page.value = 1
  selectedIds.value = []
  loadList()
}

const resetFilters = () => {
  filters.keyword = ''
  filters.category = ''
  filters.year = ''
  filters.verify_status = ''
  filters.sort = 'default'
  applyFilters()
}

const onPageChange = (value) => {
  page.value = value
  selectedIds.value = []
  loadList()
}

const onSizeChange = (value) => {
  pageSize.value = value
  page.value = 1
  selectedIds.value = []
  loadList()
}

const applyTopicFilters = () => {
  topicPage.value = 1
  loadTopics()
}

const resetTopicFilters = () => {
  topicFilters.keyword = ''
  topicFilters.field = ''
  applyTopicFilters()
}

const onTopicPageChange = (value) => {
  topicPage.value = value
  loadTopics()
}

const onTopicSizeChange = (value) => {
  topicPageSize.value = value
  topicPage.value = 1
  loadTopics()
}

const onTabChange = (name) => {
  if (name === 'topics' && !topics.value.length) {
    loadTopicFields()
    loadTopics()
  }
}

const reload = async () => {
  await loadMeta()
  if (activeTab.value === 'topics') {
    await Promise.all([loadTopicFields(), loadTopics()])
  } else {
    await loadList()
  }
}

onMounted(async () => {
  await Promise.all([loadMeta(), loadList()])
})
</script>

<style scoped>
.library-tabs {
  margin-top: -4px;
}

.library-tabs :deep(.el-tabs__header) {
  margin-bottom: 16px;
}

.result-count {
  font-size: 12px;
  color: var(--ink-muted);
  letter-spacing: 0.04em;
}

.toolbar__pickall {
  margin-right: 10px;
}

.lib-card__pick {
  margin-top: 3px;
}

.library-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 80px;
}

.lib-card {
  padding: 16px 18px 14px;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
  transition: border-color 0.18s ease, box-shadow 0.18s ease;
}

.lib-card:hover {
  border-color: var(--line-strong);
  box-shadow: var(--shadow-md);
}

.lib-card__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
}

.lib-card__title {
  flex: 1 1 320px;
  margin: 0;
  font-family: var(--font-serif);
  font-size: 16px;
  font-weight: 600;
  line-height: 1.5;
  color: var(--ink);
}

.lib-card__tags {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.lib-card__fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 10px 22px;
  margin-top: 12px;
}

.lib-field {
  min-width: 0;
}

.lib-field__label {
  display: block;
  margin-bottom: 2px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--brass);
}

.lib-field__text {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--ink-soft);
  white-space: pre-wrap;
  word-break: break-word;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.lib-card__fields.is-expanded .lib-field__text {
  display: block;
  -webkit-line-clamp: unset;
  overflow: visible;
}

.lib-card__foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid var(--line);
}

.lib-card__source {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  min-width: 0;
  font-size: 12px;
}

.lib-link {
  color: var(--indigo);
  text-decoration: none;
  word-break: break-all;
}

.lib-link:hover {
  text-decoration: underline;
}

.lib-card__actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.lib-card__origin {
  font-size: 11px;
  color: var(--ink-muted);
}

.library-pager {
  margin-top: 18px;
  justify-content: flex-end;
}
</style>
