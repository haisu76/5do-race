<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Overview</p>
        <h1 class="page-title">仪表盘</h1>
        <p class="page-subtitle">
          {{ greeting }}，{{ userStore.user?.name }}。这里汇总了您的赛事、指导与项目档案。
        </p>
      </div>
      <div class="page-actions">
        <el-date-picker
          v-model="dateRange"
          class="range-picker"
          type="daterange"
          range-separator="至"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          value-format="YYYY-MM-DD"
          @change="loadStats"
        />
        <el-button v-if="dateRange" @click="clearDateRange">清除</el-button>
      </div>
    </div>

    <div v-if="!stats" class="metric-grid">
      <div v-for="i in 6" :key="i" class="metric">
        <div class="skeleton" style="width: 38px; height: 38px; border-radius: 11px" />
        <div class="skeleton" style="width: 56px; height: 12px; margin-top: 16px" />
        <div class="skeleton" style="width: 84px; height: 30px; margin-top: 8px" />
      </div>
    </div>
    <div v-else class="metric-grid">
      <div
        v-for="item in statsCards"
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

    <div class="dash-grid">
      <section class="panel">
        <div class="panel__head">
          <h2 class="panel__title">按比赛级别分布</h2>
          <span class="panel__hint">全部赛事档案</span>
        </div>
        <div class="panel__body">
          <v-chart v-if="hasLevelData" :option="levelChartOption" autoresize style="height: 286px" />
          <div v-else class="empty-state" style="padding: 44px 12px">
            <div class="empty-state__mark"><el-icon><PieChartIcon /></el-icon></div>
            <p class="empty-state__title">暂无级别数据</p>
            <p class="empty-state__desc">新增比赛并填写「级别」后，这里会自动生成分布图。</p>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel__head">
          <h2 class="panel__title">按比赛类型分布</h2>
          <span class="panel__hint">按赛事类型统计</span>
        </div>
        <div class="panel__body">
          <v-chart v-if="hasTypeData" :option="typeChartOption" autoresize style="height: 286px" />
          <div v-else class="empty-state" style="padding: 44px 12px">
            <div class="empty-state__mark"><el-icon><Histogram /></el-icon></div>
            <p class="empty-state__title">暂无类型数据</p>
            <p class="empty-state__desc">在比赛信息中补充「类型」后，即可查看类型分布。</p>
          </div>
        </div>
      </section>
    </div>

    <section class="panel activity-panel">
      <div class="panel__head">
        <h2 class="panel__title">近期活动</h2>
        <span class="panel__hint">最新归档记录</span>
      </div>
      <div class="panel__body">
        <div v-if="stats && !stats.recent_activities?.length" class="empty-state" style="padding: 40px 12px">
          <div class="empty-state__mark"><el-icon><Clock /></el-icon></div>
          <p class="empty-state__title">暂无活动记录</p>
          <p class="empty-state__desc">新增比赛、参赛或项目后，动态会出现在这里。</p>
        </div>
        <ul v-else class="activity">
          <li v-for="(act, idx) in stats?.recent_activities || []" :key="idx" class="activity__item">
            <span class="activity__dot" :class="act.type === 'competition' ? 'is-competition' : 'is-project'" />
            <div class="activity__body">
              <p class="activity__title">{{ act.title }}</p>
              <p class="activity__meta">
                <span>{{ act.type === 'competition' ? '赛事' : '项目' }}</span>
                <span class="activity__sep">·</span>
                <time>{{ formatTime(act.created_at) }}</time>
              </p>
            </div>
          </li>
        </ul>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import VChart from 'vue-echarts'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { PieChart, BarChart } from 'echarts/charts'
import {
  TitleComponent,
  TooltipComponent,
  LegendComponent,
  GridComponent
} from 'echarts/components'
import {
  Trophy,
  Medal,
  UserFilled,
  Folder,
  Collection,
  Star,
  PieChart as PieChartIcon,
  Histogram,
  Clock
} from '@element-plus/icons-vue'
import { statsApi } from '@/api'
import { useUserStore } from '@/store/user'
import { useThemeStore } from '@/store/theme'

use([CanvasRenderer, PieChart, BarChart, TitleComponent, TooltipComponent, LegendComponent, GridComponent])

const userStore = useUserStore()
const themeStore = useThemeStore()
const stats = ref(null)
const dateRange = ref(null)

const greeting = computed(() => {
  const hour = new Date().getHours()
  if (hour < 6) return '夜深了'
  if (hour < 12) return '上午好'
  if (hour < 14) return '中午好'
  if (hour < 18) return '下午好'
  return '晚上好'
})

const loadStats = async () => {
  const params = {}
  if (dateRange.value) {
    params.start_date = dateRange.value[0]
    params.end_date = dateRange.value[1]
  }
  stats.value = await statsApi.dashboard(params)
}

const clearDateRange = () => {
  dateRange.value = null
  loadStats()
}

const cssVar = (name) =>
  getComputedStyle(document.documentElement).getPropertyValue(name).trim()

const chartTheme = computed(() => {
  // 依赖主题模式，切换深浅色时图表颜色同步刷新
  void themeStore.mode
  return {
    ink: cssVar('--ink-soft'),
    muted: cssVar('--ink-muted'),
    line: cssVar('--line'),
    card: cssVar('--card'),
    palette: [
      cssVar('--indigo'),
      cssVar('--seal'),
      cssVar('--brass'),
      cssVar('--success'),
      '#7d95af',
      '#b08d57'
    ]
  }
})

const statsCards = computed(() => [
  { label: '比赛总数', value: stats.value?.total_competitions || 0, unit: '场', color: cssVar('--indigo'), tint: cssVar('--tint-indigo'), icon: Trophy },
  { label: '教师参赛', value: stats.value?.total_teacher_competitions || 0, unit: '次', color: cssVar('--success'), tint: cssVar('--tint-success'), icon: Medal },
  { label: '指导学生', value: stats.value?.total_student_competitions || 0, unit: '项', color: cssVar('--brass'), tint: cssVar('--tint-brass'), icon: UserFilled },
  { label: '建设项目', value: stats.value?.total_projects || 0, unit: '个', color: cssVar('--seal'), tint: cssVar('--tint-seal'), icon: Folder },
  { label: '参考项目', value: stats.value?.total_reference_projects || 0, unit: '个', color: cssVar('--indigo-soft'), tint: cssVar('--tint-indigo'), icon: Collection },
  { label: '获奖次数', value: stats.value?.total_awards || 0, unit: '次', color: cssVar('--warning'), tint: cssVar('--tint-warning'), icon: Star }
])

const hasLevelData = computed(() => Object.keys(stats.value?.by_level || {}).length > 0)
const hasTypeData = computed(() => Object.keys(stats.value?.by_type || {}).length > 0)

const levelChartOption = computed(() => ({
  color: chartTheme.value.palette,
  tooltip: { trigger: 'item' },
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
      data: Object.entries(stats.value?.by_level || {}).map(([name, value]) => ({ name, value })),
      label: { formatter: '{b} {c}', color: chartTheme.value.ink, fontSize: 12 },
      labelLine: { lineStyle: { color: chartTheme.value.line } }
    }
  ]
}))

const typeChartOption = computed(() => ({
  color: chartTheme.value.palette,
  tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
  grid: { left: 4, right: 12, top: 20, bottom: 4, containLabel: true },
  xAxis: {
    type: 'category',
    data: Object.keys(stats.value?.by_type || {}),
    axisLine: { lineStyle: { color: chartTheme.value.line } },
    axisTick: { show: false },
    axisLabel: { color: chartTheme.value.muted, fontSize: 12 }
  },
  yAxis: {
    type: 'value',
    splitLine: { lineStyle: { color: chartTheme.value.line, type: 'dashed' } },
    axisLabel: { color: chartTheme.value.muted, fontSize: 12 }
  },
  series: [
    {
      type: 'bar',
      data: Object.values(stats.value?.by_type || {}),
      itemStyle: { color: chartTheme.value.palette[0], borderRadius: [5, 5, 0, 0] },
      barWidth: '40%'
    }
  ]
}))

const formatTime = (str) => {
  if (!str) return ''
  return new Date(str).toLocaleString('zh-CN')
}

onMounted(() => {
  loadStats()
})
</script>

<style scoped>
.range-picker {
  width: 260px;
}

.metric-grid + .dash-grid {
  margin-top: 18px;
}

.dash-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.panel__body :deep(.empty-state) {
  min-height: 286px;
  justify-content: center;
}

.activity-panel {
  margin-top: 16px;
}

.activity {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 2px;
}

.activity__item {
  display: flex;
  gap: 14px;
  padding: 12px 6px;
  border-bottom: 1px dashed var(--line);
}

.activity__item:last-child {
  border-bottom: none;
}

.activity__dot {
  position: relative;
  flex-shrink: 0;
  width: 9px;
  height: 9px;
  margin-top: 7px;
  border-radius: 50%;
  background: var(--indigo);
  box-shadow: 0 0 0 4px var(--tint-indigo);
}

.activity__dot.is-project {
  background: var(--success);
  box-shadow: 0 0 0 4px var(--tint-success);
}

.activity__body {
  min-width: 0;
}

.activity__title {
  margin: 0;
  font-size: 13.5px;
  color: var(--ink);
  line-height: 1.5;
}

.activity__meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 3px 0 0;
  font-size: 12px;
  color: var(--ink-muted);
  font-variant-numeric: tabular-nums;
}

.activity__sep {
  opacity: 0.5;
}

@media (max-width: 960px) {
  .range-picker {
    width: 100%;
  }
  .dash-grid {
    grid-template-columns: 1fr;
  }
}
</style>
