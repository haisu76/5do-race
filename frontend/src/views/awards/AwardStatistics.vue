<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Achievements</p>
        <h1 class="page-title">
          获奖情况
          <span class="page-title__count">{{ data?.total_awards || 0 }} 项</span>
        </h1>
        <p class="page-subtitle">
          汇总教师参赛与学生指导的获奖记录，仅做统计呈现，录入请前往「我的参赛」或「学生赛事」。
        </p>
      </div>
    </div>

    <div class="toolbar">
      <el-select
        v-model="filters.competition_id"
        placeholder="全部比赛"
        clearable
        filterable
        style="width: 260px"
        @change="onFilterChange"
      >
        <el-option v-for="c in competitions" :key="c.id" :label="c.title" :value="c.id" />
      </el-select>
      <el-select v-model="filters.level" placeholder="全部级别" clearable style="width: 130px" @change="onFilterChange">
        <el-option v-for="l in LEVELS" :key="l" :label="l" :value="l" />
      </el-select>
      <el-select v-model="filters.type" placeholder="全部类型" clearable style="width: 130px" @change="onFilterChange">
        <el-option v-for="t in TYPES" :key="t" :label="t" :value="t" />
      </el-select>
      <el-select v-model="filters.year" placeholder="全部年份" clearable style="width: 130px" @change="onFilterChange">
        <el-option v-for="y in data?.available_years || []" :key="y" :label="`${y} 年`" :value="y" />
      </el-select>
      <el-select v-model="filters.audience" placeholder="全部受众" clearable style="width: 130px" @change="onFilterChange">
        <el-option label="教师" value="teacher" />
        <el-option label="学生" value="student" />
      </el-select>
      <el-select v-model="filters.award" placeholder="全部获奖等级" clearable style="width: 150px" @change="onFilterChange">
        <el-option v-for="a in data?.available_awards || []" :key="a" :label="a" :value="a" />
      </el-select>
      <el-button :icon="Refresh" @click="resetFilters">重置筛选</el-button>
    </div>

    <div v-if="!data" class="metric-grid">
      <div v-for="i in 4" :key="i" class="metric">
        <div class="skeleton" style="width: 38px; height: 38px; border-radius: 11px" />
        <div class="skeleton" style="width: 56px; height: 12px; margin-top: 16px" />
        <div class="skeleton" style="width: 84px; height: 30px; margin-top: 8px" />
      </div>
    </div>

    <template v-else>
      <div class="metric-grid">
        <div
          v-for="item in metricCards"
          :key="item.label"
          class="metric"
          :style="{ '--metric-color': item.color, '--metric-tint': item.tint }"
        >
          <div class="metric__icon">
            <el-icon><component :is="item.icon" /></el-icon>
          </div>
          <div class="metric__label">{{ item.label }}</div>
          <div class="metric__value">
            {{ item.value }}<span class="metric__unit">{{ item.unit }}</span>
          </div>
        </div>
      </div>

      <div v-if="!hasAnyAward" class="panel empty-panel">
        <div class="empty-state">
          <div class="empty-state__mark"><el-icon><TrophyBase /></el-icon></div>
          <p class="empty-state__title">还没有可统计的获奖记录</p>
          <p class="empty-state__desc">
            获奖统计只读取「我的参赛」与学生指导记录中的「获奖等级」字段。为参赛或指导记录填写获奖等级后，这里会自动生成分布与趋势。
          </p>
          <div class="empty-state__action empty-actions">
            <el-button @click="$router.push('/my-competitions')">去我的参赛</el-button>
            <el-button type="primary" @click="$router.push('/student-competitions')">去学生赛事</el-button>
          </div>
        </div>
      </div>

      <div v-else-if="!data.total_awards" class="panel empty-panel">
        <div class="empty-state">
          <div class="empty-state__mark"><el-icon><Filter /></el-icon></div>
          <p class="empty-state__title">没有符合筛选条件的获奖记录</p>
          <p class="empty-state__desc">当前筛选组合下暂无数据，可清空部分条件后重新查看。</p>
          <div class="empty-state__action">
            <el-button @click="resetFilters">重置筛选</el-button>
          </div>
        </div>
      </div>

      <template v-else>
        <div class="chart-grid">
          <section class="panel">
            <div class="panel__head">
              <h2 class="panel__title">获奖等级分布</h2>
              <span class="panel__hint">共 {{ data.total_awards }} 项</span>
            </div>
            <div class="panel__body">
              <v-chart v-if="hasAwardData" :option="awardChartOption" autoresize style="height: 300px" />
              <div v-else class="empty-state" style="padding: 44px 12px">
                <div class="empty-state__mark"><el-icon><PieChartIcon /></el-icon></div>
                <p class="empty-state__title">暂无等级数据</p>
                <p class="empty-state__desc">调整筛选条件后可查看获奖等级分布。</p>
              </div>
            </div>
          </section>

          <section class="panel">
            <div class="panel__head">
              <h2 class="panel__title">年份趋势</h2>
              <span class="panel__hint">按比赛年份统计</span>
            </div>
            <div class="panel__body">
              <v-chart v-if="hasYearData" :option="yearChartOption" autoresize style="height: 300px" />
              <div v-else class="empty-state" style="padding: 44px 12px">
                <div class="empty-state__mark"><el-icon><TrendCharts /></el-icon></div>
                <p class="empty-state__title">暂无年份数据</p>
                <p class="empty-state__desc">比赛时间缺失的记录不计入趋势。</p>
              </div>
            </div>
          </section>
        </div>

        <section class="panel rank-panel">
          <div class="panel__head">
            <h2 class="panel__title">按比赛排名</h2>
            <span class="panel__hint">获奖数量 Top {{ rankRows.length }}</span>
          </div>
          <div class="panel__body">
            <v-chart
              v-if="rankRows.length"
              :option="rankChartOption"
              autoresize
              :style="{ height: `${Math.max(260, rankRows.length * 38 + 56)}px` }"
            />
            <div v-else class="empty-state" style="padding: 44px 12px">
              <div class="empty-state__mark"><el-icon><Histogram /></el-icon></div>
              <p class="empty-state__title">暂无比赛排名</p>
              <p class="empty-state__desc">调整筛选条件后可查看各比赛的获奖数量排名。</p>
            </div>
          </div>
        </section>

        <section class="panel table-panel">
          <div class="panel__head">
            <h2 class="panel__title">获奖明细</h2>
            <span class="panel__hint">{{ data.total_awards }} 条记录</span>
          </div>
          <div class="panel__body panel__body--flush">
            <el-table :data="pagedItems" size="default">
              <el-table-column label="序号" width="58" align="center">
                <template #default="{ $index }">
                  <span class="mono-num text-muted">{{ (page - 1) * pageSize + $index + 1 }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="competition_title" label="比赛名称" min-width="220" show-overflow-tooltip>
                <template #default="{ row }">
                  <span class="table-title">{{ row.competition_title }}</span>
                </template>
              </el-table-column>
              <el-table-column label="级别" width="88">
                <template #default="{ row }">
                  <span class="pill pill--outline">{{ row.level }}</span>
                </template>
              </el-table-column>
              <el-table-column label="类型" min-width="110">
                <template #default="{ row }">
                  <template v-if="row.type.length">
                    <span v-for="t in row.type" :key="t" class="chip" style="margin: 2px 4px 2px 0">{{ t }}</span>
                  </template>
                  <span v-else class="text-muted">—</span>
                </template>
              </el-table-column>
              <el-table-column label="年份" width="76" align="center">
                <template #default="{ row }">
                  <span class="mono-num">{{ row.year || '—' }}</span>
                </template>
              </el-table-column>
              <el-table-column label="教师/学生" width="112">
                <template #default="{ row }">
                  <span class="pill" :class="row.audience === '教师' ? 'pill--indigo' : 'pill--success'">
                    {{ row.audience }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column label="获奖等级" width="100">
                <template #default="{ row }">
                  <span class="pill pill--brass">{{ row.award }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="participant" label="参赛人或队伍" min-width="180" show-overflow-tooltip>
                <template #default="{ row }">
                  <span>{{ row.participant }}</span>
                  <span v-if="row.audience === '学生' && row.teacher_name" class="row-sub">
                    指导教师 {{ row.teacher_name }}
                  </span>
                </template>
              </el-table-column>
              <template #empty>
                <div class="empty-state" style="padding: 32px 12px">
                  <p class="empty-state__title">当前筛选下没有记录</p>
                  <p class="empty-state__desc">可重置筛选条件后查看全部获奖记录。</p>
                </div>
              </template>
            </el-table>
            <el-pagination
              v-if="data.total_awards > pageSize"
              v-model:current-page="page"
              :page-size="pageSize"
              :total="data.total_awards"
              layout="total, prev, pager, next"
              background
            />
          </div>
        </section>
      </template>
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { PieChart, BarChart, LineChart } from 'echarts/charts'
import {
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent
} from 'echarts/components'
import {
  Trophy,
  TrophyBase,
  Medal,
  UserFilled,
  Refresh,
  Filter,
  TrendCharts,
  Histogram,
  PieChart as PieChartIcon
} from '@element-plus/icons-vue'
import { statsApi, competitionApi } from '@/api'
import { useThemeStore } from '@/store/theme'

use([CanvasRenderer, PieChart, BarChart, LineChart, TitleComponent, TooltipComponent, LegendComponent, GridComponent])

const LEVELS = ['国际级', '国家级', '省级', '校级', '其他']
const TYPES = ['CTF', '对抗赛', '实践赛', '作品赛', '项目', '其他']

const themeStore = useThemeStore()

const data = ref(null)
const competitions = ref([])
const page = ref(1)
const pageSize = 10

const filters = reactive({
  competition_id: null,
  level: '',
  type: '',
  year: null,
  audience: '',
  award: ''
})

const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim()

const chartTheme = computed(() => {
  void themeStore.mode
  return {
    ink: cssVar('--ink-soft'),
    muted: cssVar('--ink-muted'),
    line: cssVar('--line'),
    card: cssVar('--card'),
    palette: [cssVar('--indigo'), cssVar('--seal'), cssVar('--brass'), cssVar('--success'), '#7d95af', '#b08d57']
  }
})

const buildParams = () => {
  const params = {}
  if (filters.competition_id) params.competition_id = filters.competition_id
  if (filters.level) params.level = filters.level
  if (filters.type) params.type = filters.type
  if (filters.year) params.year = filters.year
  if (filters.audience) params.audience = filters.audience
  if (filters.award) params.award = filters.award
  return params
}

const load = async () => {
  data.value = await statsApi.awards(buildParams())
}

const loadCompetitions = async () => {
  try {
    competitions.value = await competitionApi.list({})
  } catch (e) {}
}

const onFilterChange = () => {
  page.value = 1
  load()
}

const resetFilters = () => {
  filters.competition_id = null
  filters.level = ''
  filters.type = ''
  filters.year = null
  filters.audience = ''
  filters.award = ''
  page.value = 1
  load()
}

const hasAnyAward = computed(() => (data.value?.available_awards || []).length > 0)
const hasAwardData = computed(() => Object.keys(data.value?.by_award || {}).length > 0)
const hasYearData = computed(() => (data.value?.by_year || []).length > 0)

const metricCards = computed(() => [
  { label: '获奖总数', value: data.value?.total_awards || 0, unit: '项', color: cssVar('--seal'), tint: cssVar('--tint-seal'), icon: Trophy },
  { label: '教师获奖', value: data.value?.teacher_awards || 0, unit: '项', color: cssVar('--indigo'), tint: cssVar('--tint-indigo'), icon: Medal },
  { label: '学生获奖', value: data.value?.student_awards || 0, unit: '项', color: cssVar('--success'), tint: cssVar('--tint-success'), icon: UserFilled },
  { label: '涉及比赛', value: data.value?.competition_count || 0, unit: '场', color: cssVar('--brass'), tint: cssVar('--tint-brass'), icon: TrophyBase }
])

const awardChartOption = computed(() => {
  const entries = Object.entries(data.value?.by_award || {}).sort((a, b) => b[1] - a[1])
  return {
    color: chartTheme.value.palette,
    tooltip: { trigger: 'item', formatter: '{b}：{c} 项（{d}%）' },
    legend: {
      bottom: 0,
      icon: 'circle',
      itemWidth: 8,
      itemHeight: 8,
      textStyle: { color: chartTheme.value.muted, fontSize: 12 }
    },
    series: [
      {
        type: 'pie',
        radius: ['46%', '72%'],
        center: ['50%', '44%'],
        itemStyle: { borderColor: chartTheme.value.card, borderWidth: 2, borderRadius: 4 },
        data: entries.map(([name, value]) => ({ name, value })),
        label: { formatter: '{b} {c}', color: chartTheme.value.ink, fontSize: 12 },
        labelLine: { lineStyle: { color: chartTheme.value.line } }
      }
    ]
  }
})

const yearChartOption = computed(() => {
  const rows = data.value?.by_year || []
  return {
    color: chartTheme.value.palette,
    tooltip: { trigger: 'axis', axisPointer: { type: 'line' } },
    grid: { left: 8, right: 18, top: 24, bottom: 6, containLabel: true },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: rows.map((r) => `${r.year}`),
      axisLine: { lineStyle: { color: chartTheme.value.line } },
      axisTick: { show: false },
      axisLabel: { color: chartTheme.value.muted, fontSize: 12 }
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitLine: { lineStyle: { color: chartTheme.value.line, type: 'dashed' } },
      axisLabel: { color: chartTheme.value.muted, fontSize: 12 }
    },
    series: [
      {
        name: '获奖数',
        type: 'line',
        smooth: true,
        symbolSize: 8,
        data: rows.map((r) => r.count),
        lineStyle: { width: 2.5, color: chartTheme.value.palette[0] },
        itemStyle: { color: chartTheme.value.palette[0] },
        areaStyle: { opacity: 0.14, color: chartTheme.value.palette[0] }
      }
    ]
  }
})

const rankRows = computed(() => {
  const rows = [...(data.value?.by_competition || [])]
  rows.sort((a, b) => a.count - b.count)
  return rows.slice(-8)
})

const truncate = (text, len = 18) => (text.length > len ? `${text.slice(0, len)}…` : text)

const rankChartOption = computed(() => ({
  color: chartTheme.value.palette,
  tooltip: {
    trigger: 'axis',
    axisPointer: { type: 'shadow' },
    formatter: (params) => {
      const p = params[0]
      return `${p.name}<br/>获奖 ${p.value} 项`
    }
  },
  grid: { left: 8, right: 28, top: 12, bottom: 6, containLabel: true },
  xAxis: {
    type: 'value',
    minInterval: 1,
    splitLine: { lineStyle: { color: chartTheme.value.line, type: 'dashed' } },
    axisLabel: { color: chartTheme.value.muted, fontSize: 12 }
  },
  yAxis: {
    type: 'category',
    data: rankRows.value.map((r) => truncate(r.title)),
    axisLine: { lineStyle: { color: chartTheme.value.line } },
    axisTick: { show: false },
    axisLabel: { color: chartTheme.value.ink, fontSize: 12 }
  },
  series: [
    {
      type: 'bar',
      data: rankRows.value.map((r) => r.count),
      barWidth: '52%',
      itemStyle: { color: chartTheme.value.palette[0], borderRadius: [0, 5, 5, 0] },
      label: { show: true, position: 'right', color: chartTheme.value.muted, fontSize: 12 }
    }
  ]
}))

const pagedItems = computed(() => {
  const items = data.value?.items || []
  return items.slice((page.value - 1) * pageSize, page.value * pageSize)
})

onMounted(() => {
  load()
  loadCompetitions()
})
</script>

<style scoped>
.chart-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  margin-top: 18px;
}

.rank-panel,
.table-panel {
  margin-top: 16px;
}

.empty-panel {
  margin-top: 18px;
}

.empty-panel .empty-state {
  padding: 56px 24px;
}

.empty-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  justify-content: center;
}

.row-sub {
  display: block;
  font-size: 11.5px;
  color: var(--ink-muted);
}

@media (max-width: 960px) {
  .chart-grid {
    grid-template-columns: 1fr;
  }
}
</style>
