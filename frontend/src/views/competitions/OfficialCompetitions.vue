<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Official Competitions</p>
        <h1 class="page-title">
          正式赛事
          <span class="page-title__count">{{ list.length }} 场</span>
        </h1>
        <p class="page-subtitle">
          发现比赛 → 优选赛事 → 正式赛事：这里汇总正式比赛库的全部记录，教师 / 学生赛道同库，可按来源追溯
        </p>
      </div>
      <div class="page-actions">
        <el-button :icon="Refresh" :loading="loading" @click="loadList">刷新</el-button>
      </div>
    </div>

    <div class="relation-note">
      <el-icon class="relation-note__icon"><InfoFilled /></el-icon>
      <p class="relation-note__text">
        与「教师赛事」的关系：两者读取同一份比赛数据。教师赛事只展示教师赛道（含通用）的比赛，用于编辑与登记参赛；
        正式赛事展示全部赛道比赛，并标注来源（优选赛事 / 备选赛事 / 手工录入），便于追溯比赛从哪条链路转进来。
      </p>
    </div>

    <el-tabs v-model="audience" class="audience-tabs" @tab-change="loadList">
      <el-tab-pane name="all" label="全部赛道" />
      <el-tab-pane name="teacher" label="教师赛道" />
      <el-tab-pane name="student" label="学生赛道" />
    </el-tabs>

    <div class="toolbar">
      <el-input
        v-model="filters.keyword"
        placeholder="搜索比赛名称 / 主办方 / 地点"
        clearable
        style="width: 300px"
        @keyup.enter="loadList"
        @clear="loadList"
      />
      <el-select v-model="filters.status" placeholder="全部状态" clearable style="width: 140px" @change="loadList">
        <el-option v-for="s in COMPETITION_STATUSES" :key="s" :label="s" :value="s" />
      </el-select>
      <el-select v-model="filters.level" placeholder="全部级别" clearable style="width: 140px" @change="loadList">
        <el-option v-for="l in LEVELS" :key="l" :label="l" :value="l" />
      </el-select>
      <el-button type="primary" @click="loadList">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>
      <span class="toolbar__spacer" />
      <span class="result-count">共 {{ list.length }} 场</span>
    </div>

    <div class="table-card">
      <el-table :data="list" v-loading="loading" :row-style="{ cursor: 'default' }">
        <el-table-column type="index" label="序号" width="56" align="center" />
        <el-table-column prop="title" label="比赛名称" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="table-title">{{ row.title }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="organizer" label="主办方" min-width="140" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.organizer">{{ row.organizer }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="类型" min-width="100">
          <template #default="{ row }">
            <template v-if="Array.isArray(row.type) && row.type.length">
              <span v-for="t in row.type" :key="t" class="chip" style="margin: 2px 4px 2px 0">{{ t }}</span>
            </template>
            <span v-else-if="row.type" class="chip">{{ row.type }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="级别" width="88">
          <template #default="{ row }">
            <span v-if="row.level" class="pill pill--outline">{{ row.level }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="推荐指数" width="118" align="center" sortable prop="weight">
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
        <el-table-column label="赛道" width="88" align="center">
          <template #default="{ row }">
            <span class="pill" :class="audienceCls(row.audience)">{{ audienceText(row.audience) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="报名截止" width="122" align="center">
          <template #default="{ row }">
            <span class="mono-num">{{ row.registration_deadline || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="初赛时间" width="122" align="center">
          <template #default="{ row }">
            <span class="mono-num">{{ row.preliminary_date || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="决赛时间" width="122" align="center">
          <template #default="{ row }">
            <span class="mono-num">{{ row.final_date || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="96" align="center">
          <template #default="{ row }">
            <span v-if="row.status" class="pill" :class="statusClass(row.status)">
              <span class="pill__dot" />{{ row.status }}
            </span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="来源" width="120" align="center" fixed="right">
          <template #default="{ row }">
            <span class="pill" :class="sourceCls(row.source)">{{ sourceText(row.source) }}</span>
          </template>
        </el-table-column>

        <template #empty>
          <div class="empty-state">
            <div class="empty-state__mark"><el-icon><Trophy /></el-icon></div>
            <p class="empty-state__title">还没有正式赛事记录</p>
            <p class="empty-state__desc">
              可从「优选赛事」一键转入，或在「备选赛事」直接转入正式赛事。
            </p>
          </div>
        </template>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { Refresh, Trophy, InfoFilled } from '@element-plus/icons-vue'
import { competitionApi } from '@/api'
import { COMPETITION_STATUSES, competitionStatusClass as statusClass } from '@/constants/competitionStatus'

const LEVELS = ['国际级', '国家级', '省级', '校级', '其他']

const audience = ref('all')
const list = ref([])
const loading = ref(false)
const filters = reactive({ keyword: '', status: '', level: '' })

const SOURCE_CLASS = {
  优选赛事: 'pill--indigo',
  备选赛事: 'pill--brass',
  手工录入: 'pill--outline'
}

const sourceText = (value) => value || '手工录入'
const sourceCls = (value) => SOURCE_CLASS[value] || 'pill--outline'

const audienceText = (value) => {
  if (value === 'teacher') return '教师'
  if (value === 'student') return '学生'
  return '通用'
}

const audienceCls = (value) => {
  if (value === 'teacher') return 'pill--indigo'
  if (value === 'student') return 'pill--brass'
  return 'pill--outline'
}

const loadList = async () => {
  loading.value = true
  try {
    list.value = await competitionApi.list({
      keyword: filters.keyword || undefined,
      status: filters.status || undefined,
      level: filters.level || undefined,
      audience: audience.value === 'all' ? undefined : audience.value
    })
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filters.keyword = ''
  filters.status = ''
  filters.level = ''
  loadList()
}

onMounted(loadList)
</script>

<style scoped>
.relation-note {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 14px;
  padding: 10px 14px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius);
  background: var(--el-fill-color-lighter);
}

.relation-note__icon {
  margin-top: 2px;
  color: var(--brass);
}

.relation-note__text {
  margin: 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--ink-soft);
}

.audience-tabs {
  margin-top: -4px;
}

.audience-tabs :deep(.el-tabs__header) {
  margin-bottom: 14px;
}

.result-count {
  font-size: 12px;
  color: var(--ink-muted);
  letter-spacing: 0.04em;
}
</style>
