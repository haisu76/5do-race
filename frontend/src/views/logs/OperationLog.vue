<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Operation Logs</p>
        <h1 class="page-title">
          操作日志
          <span class="page-title__count">{{ total }} 条</span>
        </h1>
        <p class="page-subtitle">记录所有写操作的操作人、时间、接口、结果与来源 IP（密码、密钥等敏感字段不入库）</p>
      </div>
      <div class="page-actions">
        <el-button :icon="Refresh" :loading="loading" @click="load">刷新</el-button>
      </div>
    </div>

    <div class="toolbar toolbar--wrap">
      <el-date-picker
        v-model="filters.range"
        type="datetimerange"
        range-separator="至"
        start-placeholder="开始时间"
        end-placeholder="结束时间"
        value-format="YYYY-MM-DDTHH:mm:ss"
        style="width: 360px"
      />
      <el-select v-model="filters.operator" placeholder="全部操作人" clearable filterable allow-create style="width: 160px">
        <el-option v-for="name in operators" :key="name" :label="name" :value="name" />
      </el-select>
      <el-select v-model="filters.module" placeholder="全部模块" clearable style="width: 150px">
        <el-option v-for="item in modules" :key="item.value" :label="item.label" :value="item.value" />
      </el-select>
      <el-select v-model="filters.result" placeholder="全部结果" clearable style="width: 120px">
        <el-option label="成功" value="success" />
        <el-option label="失败" value="failed" />
      </el-select>
      <el-input
        v-model="filters.keyword"
        placeholder="接口路径 / 对象信息"
        clearable
        style="width: 200px"
        @keyup.enter="search"
      />
      <el-button type="primary" @click="search">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>
    </div>

    <div class="table-card">
      <el-table :data="list" v-loading="loading">
        <el-table-column label="时间" width="170">
          <template #default="{ row }">
            <span class="mono-num">{{ formatTime(row.created_at) || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作人" width="140">
          <template #default="{ row }">
            <template v-if="row.operator">
              <strong>{{ row.operator_name || row.operator }}</strong>
              <small v-if="row.operator_name" class="muted">@{{ row.operator }}</small>
            </template>
            <span v-else class="muted">未登录</span>
          </template>
        </el-table-column>
        <el-table-column label="模块" width="110">
          <template #default="{ row }">{{ moduleLabel(row.module) }}</template>
        </el-table-column>
        <el-table-column label="操作" min-width="300">
          <template #default="{ row }">
            <div class="op-cell">
              <span class="pill" :class="methodClass(row.method)">{{ row.method }}</span>
              <code class="op-cell__path">{{ row.path }}</code>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="对象信息" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">{{ row.action || '—' }}</template>
        </el-table-column>
        <el-table-column label="结果" width="120">
          <template #default="{ row }">
            <span v-if="row.result === 'success'" class="pill pill--success">
              <span class="pill__dot" />{{ row.status_code }}
            </span>
            <span v-else class="pill pill--seal">{{ row.status_code }}</span>
          </template>
        </el-table-column>
        <el-table-column label="来源 IP" width="150">
          <template #default="{ row }">
            <span class="mono-num">{{ row.ip || '—' }}</span>
          </template>
        </el-table-column>

        <template #empty>
          <div class="empty-state">
            <div class="empty-state__mark"><el-icon><Document /></el-icon></div>
            <p class="empty-state__title">没有匹配的操作日志</p>
            <p class="empty-state__desc">尝试调整时间范围、操作人或模块筛选条件。</p>
          </div>
        </template>
      </el-table>

      <div class="pager">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[20, 50, 100]"
          layout="total, sizes, prev, pager, next"
          background
          @current-change="load"
          @size-change="search"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { Refresh, Document } from '@element-plus/icons-vue'
import { operationLogApi } from '@/api'

const list = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const loading = ref(false)
const modules = ref([])
const operators = ref([])

const filters = reactive({
  range: null,
  operator: '',
  module: '',
  result: '',
  keyword: ''
})

const pad = (value) => String(value).padStart(2, '0')

const formatTime = (value) => {
  if (!value) return ''
  let text = String(value)
  // 后端存储 UTC；SQLite 返回的时间不带时区标记，补 Z 后按本地时区展示
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?$/.test(text)) text += 'Z'
  const date = new Date(text)
  if (Number.isNaN(date.getTime())) return String(value)
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

const toUtcIso = (localValue) => {
  if (!localValue) return undefined
  const date = new Date(localValue)
  return Number.isNaN(date.getTime()) ? undefined : date.toISOString()
}

const methodClass = (method) => {
  if (method === 'DELETE') return 'pill--seal'
  if (method === 'PUT' || method === 'PATCH') return 'pill--brass'
  return 'pill--indigo'
}

const moduleLabel = (value) => {
  if (!value) return '—'
  return modules.value.find((item) => item.value === value)?.label || value
}

const load = async () => {
  loading.value = true
  try {
    const start = filters.range?.[0]
    const end = filters.range?.[1]
    const data = await operationLogApi.list({
      start: toUtcIso(start),
      end: toUtcIso(end),
      operator: filters.operator || undefined,
      module: filters.module || undefined,
      result: filters.result || undefined,
      keyword: filters.keyword || undefined,
      page: page.value,
      page_size: pageSize.value
    })
    list.value = data.items || []
    total.value = data.total || 0
  } finally {
    loading.value = false
  }
}

const search = () => {
  page.value = 1
  load()
}

const resetFilters = () => {
  filters.range = null
  filters.operator = ''
  filters.module = ''
  filters.result = ''
  filters.keyword = ''
  search()
}

const loadOptions = async () => {
  try {
    const [moduleList, operatorList] = await Promise.all([
      operationLogApi.modules(),
      operationLogApi.operators()
    ])
    modules.value = moduleList || []
    operators.value = operatorList || []
  } catch (e) {
    // 选项加载失败不影响日志查询
  }
}

onMounted(() => {
  loadOptions()
  load()
})
</script>

<style scoped>
.toolbar--wrap {
  flex-wrap: wrap;
}

.op-cell {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.op-cell__path {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  color: var(--ink-soft);
}

.muted {
  color: var(--ink-muted);
  font-size: 11.5px;
  margin-left: 4px;
}

.pager {
  display: flex;
  justify-content: flex-end;
  padding: 14px 4px 4px;
}
</style>
