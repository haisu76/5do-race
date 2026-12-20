<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">System Settings</p>
        <h1 class="page-title">系统设置</h1>
        <p class="page-subtitle">配置优选赛事自动检索、DeepSeek 智能导入、访问白名单与数据备份</p>
      </div>
      <div class="page-actions">
        <el-button :icon="Document" @click="router.push('/operation-logs')">操作日志</el-button>
      </div>
    </div>

    <div class="settings-layout">
      <div class="settings-main">
        <section class="panel">
          <div class="panel__head">
            <h2 class="panel__title">优选赛事 · 搜索配置</h2>
            <el-icon class="panel__icon"><Search /></el-icon>
          </div>
          <div class="panel__body">
            <el-form label-position="top">
              <el-form-item label="搜索关键词">
                <el-input
                  v-model="searchKeyword"
                  placeholder="多个关键词用逗号分隔，如：人工智能,物联网,CTF"
                  type="textarea"
                  :rows="4"
                />
                <p class="field-tip">系统将根据这些关键词自动检索相关赛事，并汇总到「优选赛事」页面。</p>
              </el-form-item>
              <el-form-item style="margin-bottom: 0">
                <div class="settings-actions">
                  <el-button type="primary" :loading="savingKeyword" @click="saveKeyword">保存配置</el-button>
                  <el-button v-if="searchKeyword" @click="goSearch">前往搜索</el-button>
                </div>
              </el-form-item>
            </el-form>
          </div>
        </section>

        <section class="panel">
          <div class="panel__head">
            <h2 class="panel__title">DeepSeek 智能导入</h2>
            <el-icon class="panel__icon"><MagicStick /></el-icon>
          </div>
          <div class="panel__body">
            <el-form label-position="top">
              <el-form-item label="启用智能导入">
                <el-switch v-model="deepseek.enabled" active-text="启用" inactive-text="停用" />
                <p class="field-tip">开启后，「参考项目 → 智能导入」可将上传文件或网页解析为结构化项目信息。</p>
              </el-form-item>
              <el-row :gutter="16">
                <el-col :xs="24" :sm="14">
                  <el-form-item label="接口地址（Base URL）">
                    <el-input v-model="deepseek.base_url" placeholder="https://api.deepseek.com" />
                  </el-form-item>
                </el-col>
                <el-col :xs="24" :sm="10">
                  <el-form-item label="模型">
                    <el-input v-model="deepseek.model" placeholder="deepseek-chat" />
                  </el-form-item>
                </el-col>
              </el-row>
              <el-form-item label="API Key">
                <el-input
                  v-model="deepseek.api_key"
                  type="password"
                  show-password
                  autocomplete="new-password"
                  :placeholder="apiKeyPlaceholder"
                />
                <p class="field-tip">
                  <template v-if="deepseek.api_key_set">已保存密钥（{{ deepseek.api_key_masked }}），留空表示不修改。</template>
                  <template v-else>尚未配置密钥，保存后才可使用智能导入。</template>
                  密钥仅保存在服务端数据库，接口只返回脱敏值。
                </p>
              </el-form-item>
              <el-form-item style="margin-bottom: 0">
                <div class="settings-actions">
                  <el-button type="primary" :loading="savingDeepseek" @click="saveDeepseek">保存 DeepSeek 配置</el-button>
                  <el-button v-if="deepseek.api_key_set" :loading="clearingDeepseek" @click="clearDeepseekKey">清除密钥</el-button>
                </div>
              </el-form-item>
            </el-form>
          </div>
        </section>

        <section class="panel">
          <div class="panel__head">
            <h2 class="panel__title">平台访问白名单</h2>
            <el-icon class="panel__icon"><Lock /></el-icon>
          </div>
          <div class="panel__body">
            <el-alert v-if="whitelist.current_ip" :closable="false" class="inline-alert" type="info" show-icon>
              <template #title>
                当前访问 IP：<strong class="mono-num">{{ whitelist.current_ip }}</strong>
                <span v-if="whitelist.current_ip_is_loopback">（本机回环地址，始终放行）</span>
                <span v-else-if="whitelist.enabled && whitelist.current_ip_allowed" class="text-success">（已包含在白名单内）</span>
                <span v-else-if="whitelist.enabled && !whitelist.current_ip_allowed" class="text-danger">（不在白名单内，保存后你将无法访问）</span>
              </template>
            </el-alert>

            <el-form label-position="top">
              <el-form-item label="启用白名单">
                <el-switch v-model="whitelist.enabled" active-text="启用" inactive-text="停用" />
                <p class="field-tip">
                  停用时所有 IP 均可访问；启用后仅白名单内的 IP / 网段可访问，登录接口同样受限。
                  服务器本机（127.0.0.1）始终放行，作为误拦时的自救通道。
                </p>
              </el-form-item>
              <el-form-item label="允许访问的 IP / 网段">
                <el-input
                  v-model="whitelist.entriesText"
                  type="textarea"
                  :rows="5"
                  placeholder="每行一个，如：&#10;192.168.1.0/24&#10;192.168.1.100"
                />
                <p class="field-tip">
                  支持单个 IP（10.0.0.5）或 CIDR 网段（10.0.0.0/24），也可用逗号分隔。
                  平台部署在 nginx 之后，会通过 X-Forwarded-For 取真实来源 IP。
                </p>
              </el-form-item>
              <el-form-item style="margin-bottom: 0">
                <div class="settings-actions">
                  <el-button type="primary" :loading="savingWhitelist" @click="saveWhitelist">保存白名单</el-button>
                  <el-button :loading="loadingWhitelist" @click="loadWhitelist">刷新当前 IP</el-button>
                </div>
              </el-form-item>
            </el-form>
          </div>
        </section>

        <section class="panel">
          <div class="panel__head">
            <h2 class="panel__title">数据自动备份</h2>
            <el-icon class="panel__icon"><Files /></el-icon>
          </div>
          <div class="panel__body">
            <el-alert v-if="backupMeta.storage && backupMeta.storage.database_type === 'postgresql' && !backupMeta.storage.pg_dump_available"
              :closable="false" class="inline-alert" type="error" show-icon
              title="服务器未安装 pg_dump，自动备份会失败，请先安装 postgresql-client" />

            <el-form label-position="top">
              <el-row :gutter="16">
                <el-col :xs="24" :sm="8">
                  <el-form-item label="自动备份">
                    <el-switch v-model="backup.enabled" active-text="启用" inactive-text="停用" />
                  </el-form-item>
                </el-col>
                <el-col :xs="12" :sm="8">
                  <el-form-item label="执行时间">
                    <div class="time-picker">
                      <el-select v-model="backup.hour" style="width: 92px">
                        <el-option v-for="h in hourOptions" :key="h" :label="`${pad(h)} 时`" :value="h" />
                      </el-select>
                      <el-select v-model="backup.minute" style="width: 92px">
                        <el-option v-for="m in minuteOptions" :key="m" :label="`${pad(m)} 分`" :value="m" />
                      </el-select>
                    </div>
                  </el-form-item>
                </el-col>
                <el-col :xs="12" :sm="8">
                  <el-form-item label="保留份数">
                    <el-input-number v-model="backup.keep" :min="1" :max="60" style="width: 130px" />
                  </el-form-item>
                </el-col>
              </el-row>
              <p class="field-tip" style="margin-top: -6px">
                每天 {{ pad(backup.hour) }}:{{ pad(backup.minute) }} 自动执行（时区 {{ backupMeta.scheduler?.timezone || 'Asia/Shanghai' }}），
                仅保留最近 {{ backup.keep }} 份备份。
                <template v-if="backupMeta.scheduler?.next_run_at">
                  下次执行：{{ formatTime(backupMeta.scheduler.next_run_at) }}。
                </template>
                <template v-if="backupMeta.storage?.backup_dir">
                  存储目录：{{ backupMeta.storage.backup_dir }}（{{ backupMeta.storage.database_type === 'sqlite' ? 'SQLite 直接复制库文件' : 'pg_dump 导出' }}）。
                </template>
              </p>
              <el-form-item style="margin-bottom: 0">
                <div class="settings-actions">
                  <el-button type="primary" :loading="savingBackup" @click="saveBackupConfig">保存备份配置</el-button>
                  <el-button :loading="runningBackup" :icon="Refresh" @click="runBackupNow">立即备份</el-button>
                  <el-button :loading="loadingBackup" @click="loadBackup">刷新记录</el-button>
                </div>
              </el-form-item>
            </el-form>

            <el-table :data="backupRecords" v-loading="loadingBackup" size="small" class="backup-table">
              <el-table-column label="备份时间" min-width="150">
                <template #default="{ row }">{{ formatTime(row.finished_at || row.started_at || row.created_at) || '—' }}</template>
              </el-table-column>
              <el-table-column prop="filename" label="文件" min-width="200" show-overflow-tooltip>
                <template #default="{ row }">{{ row.filename || '—' }}</template>
              </el-table-column>
              <el-table-column label="大小" width="92" align="right">
                <template #default="{ row }">{{ formatSize(row.size_bytes) }}</template>
              </el-table-column>
              <el-table-column label="来源" width="82" align="center">
                <template #default="{ row }">{{ row.trigger === 'scheduled' ? '定时' : '手动' }}</template>
              </el-table-column>
              <el-table-column label="状态" width="92" align="center">
                <template #default="{ row }">
                  <span v-if="row.status === 'success'" class="pill pill--success"><span class="pill__dot" />成功</span>
                  <span v-else-if="row.status === 'failed'" class="pill pill--seal">失败</span>
                  <span v-else class="pill pill--outline">进行中</span>
                </template>
              </el-table-column>
              <el-table-column label="说明" min-width="180" show-overflow-tooltip>
                <template #default="{ row }">
                  <span :class="{ 'text-danger': row.status === 'failed' }">{{ row.message || '—' }}</span>
                </template>
              </el-table-column>
              <el-table-column label="操作" width="90" align="right" fixed="right">
                <template #default="{ row }">
                  <el-button size="small" link type="primary" :disabled="!row.downloadable" @click="downloadBackup(row)">下载</el-button>
                </template>
              </el-table-column>
              <template #empty>
                <div class="empty-state">
                  <p class="empty-state__title">暂无备份记录</p>
                  <p class="empty-state__desc">可点击「立即备份」生成第一份备份，或等待自动备份执行。</p>
                </div>
              </template>
            </el-table>
          </div>
        </section>
      </div>

      <div class="settings-side">
        <section class="panel">
          <div class="panel__head">
            <h2 class="panel__title">系统信息</h2>
          </div>
          <div class="panel__body">
            <dl class="kv-list">
              <div class="kv">
                <dt class="kv__label">平台版本</dt>
                <dd class="kv__value mono-num">v1.0</dd>
              </div>
              <div class="kv">
                <dt class="kv__label">数据范围</dt>
                <dd class="kv__value">赛事 · 参赛 · 项目 · 参考资料</dd>
              </div>
              <div class="kv">
                <dt class="kv__label">适用对象</dt>
                <dd class="kv__value">高校教师团队</dd>
              </div>
              <div class="kv">
                <dt class="kv__label">部署方式</dt>
                <dd class="kv__value">校内服务器 / 本地部署</dd>
              </div>
            </dl>
          </div>
        </section>

        <section class="panel about-panel">
          <div class="panel__body">
            <p class="about-panel__mark">About</p>
            <p class="about-panel__text">
              竞赛项目管理平台用于高校教师团队管理竞赛信息、参赛记录、指导队伍与项目成果，
              让每一次参赛与迭代都有据可查。
            </p>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive, ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Search, MagicStick, Lock, Files, Refresh, Document } from '@element-plus/icons-vue'
import { settingsApi, aiImportApi, ipWhitelistApi, backupApi } from '@/api'
import { useRouter } from 'vue-router'

const router = useRouter()
const searchKeyword = ref('')
const savingKeyword = ref(false)

const deepseek = reactive({
  enabled: false,
  base_url: 'https://api.deepseek.com',
  model: 'deepseek-chat',
  api_key: '',
  api_key_set: false,
  api_key_masked: ''
})
const savingDeepseek = ref(false)
const clearingDeepseek = ref(false)
const apiKeyPlaceholder = computed(() =>
  deepseek.api_key_set ? `已保存 ${deepseek.api_key_masked}，留空不修改` : '请输入 DeepSeek API Key（sk-...）'
)

const loadSettings = async () => {
  try {
    const data = await settingsApi.get()
    searchKeyword.value = data.settings?.search_keyword || ''
  } catch (e) {
    // 非管理员可能无权访问，静默处理
  }
}

const applyDeepseekConfig = (data) => {
  deepseek.enabled = Boolean(data.enabled)
  deepseek.base_url = data.base_url || 'https://api.deepseek.com'
  deepseek.model = data.model || 'deepseek-chat'
  deepseek.api_key = ''
  deepseek.api_key_set = Boolean(data.api_key_set)
  deepseek.api_key_masked = data.api_key_masked || ''
}

const loadDeepseekConfig = async () => {
  try {
    applyDeepseekConfig(await aiImportApi.getConfig())
  } catch (e) {
    // 非管理员或接口异常时静默处理
  }
}

const saveDeepseek = async () => {
  if (!deepseek.base_url.trim() || !deepseek.model.trim()) {
    ElMessage.warning('请填写接口地址与模型名称')
    return
  }
  savingDeepseek.value = true
  try {
    const data = await aiImportApi.updateConfig({
      enabled: deepseek.enabled,
      base_url: deepseek.base_url.trim(),
      model: deepseek.model.trim(),
      api_key: deepseek.api_key.trim() || null,
      clear_api_key: false
    })
    applyDeepseekConfig(data)
    ElMessage.success('DeepSeek 配置已保存')
  } finally {
    savingDeepseek.value = false
  }
}

const clearDeepseekKey = async () => {
  try {
    await ElMessageBox.confirm('确认清除已保存的 DeepSeek API Key？清除后智能导入将不可用。', '提示', {
      type: 'warning'
    })
  } catch (e) {
    return
  }
  clearingDeepseek.value = true
  try {
    const data = await aiImportApi.updateConfig({
      enabled: false,
      base_url: deepseek.base_url.trim(),
      model: deepseek.model.trim(),
      api_key: null,
      clear_api_key: true
    })
    applyDeepseekConfig(data)
    ElMessage.success('已清除 DeepSeek API Key')
  } finally {
    clearingDeepseek.value = false
  }
}

const saveKeyword = async () => {
  savingKeyword.value = true
  try {
    await settingsApi.update({ key: 'search_keyword', value: searchKeyword.value })
    ElMessage.success('搜索关键词已保存')
  } finally {
    savingKeyword.value = false
  }
}

const goSearch = () => {
  router.push('/recommended')
}

/* ---------- 访问白名单 ---------- */
const whitelist = reactive({
  enabled: false,
  entriesText: '',
  current_ip: '',
  current_ip_allowed: true,
  current_ip_is_loopback: false
})
const loadingWhitelist = ref(false)
const savingWhitelist = ref(false)

const applyWhitelist = (data) => {
  whitelist.enabled = Boolean(data.enabled)
  whitelist.entriesText = (data.entries || []).join('\n')
  whitelist.current_ip = data.current_ip || ''
  whitelist.current_ip_allowed = Boolean(data.current_ip_allowed)
  whitelist.current_ip_is_loopback = Boolean(data.current_ip_is_loopback)
}

const loadWhitelist = async () => {
  loadingWhitelist.value = true
  try {
    applyWhitelist(await ipWhitelistApi.get())
  } catch (e) {
    // 非管理员或接口异常时静默处理
  } finally {
    loadingWhitelist.value = false
  }
}

const parseEntries = () =>
  whitelist.entriesText
    .split(/[\s,;，；、]+/)
    .map((item) => item.trim())
    .filter(Boolean)

const saveWhitelist = async () => {
  const entries = parseEntries()
  if (whitelist.enabled && !entries.length) {
    ElMessage.warning('启用白名单前请至少填写一个允许访问的 IP 或网段')
    return
  }
  if (whitelist.enabled) {
    try {
      await ElMessageBox.confirm(
        '启用后仅白名单内的 IP / 网段可访问平台（登录接口同样受限），确认保存并启用？',
        '启用访问白名单',
        { type: 'warning', confirmButtonText: '确认启用' }
      )
    } catch (e) {
      return
    }
  }

  const submit = (force) => ipWhitelistApi.update({ enabled: whitelist.enabled, entries, force })

  savingWhitelist.value = true
  try {
    applyWhitelist(await submit(false))
    ElMessage.success(whitelist.enabled ? '白名单已启用' : '白名单已停用')
  } catch (e) {
    const detail = e.response?.data?.detail || ''
    if (detail.includes('不在白名单内')) {
      try {
        await ElMessageBox.confirm(`${detail}。确认仍然保存？`, '风险确认', {
          type: 'warning',
          confirmButtonText: '仍然保存'
        })
      } catch (err) {
        return
      }
      applyWhitelist(await submit(true))
      ElMessage.warning('已保存，但当前 IP 不在白名单内，刷新页面后将无法访问平台')
    }
  } finally {
    savingWhitelist.value = false
  }
}

/* ---------- 数据备份 ---------- */
const pad = (value) => String(value).padStart(2, '0')
const hourOptions = Array.from({ length: 24 }, (_, i) => i)
const minuteOptions = Array.from({ length: 12 }, (_, i) => i * 5)

const backup = reactive({ enabled: true, hour: 3, minute: 0, keep: 7 })
const backupMeta = reactive({ scheduler: {}, storage: {} })
const backupRecords = ref([])
const loadingBackup = ref(false)
const savingBackup = ref(false)
const runningBackup = ref(false)

const formatTime = (value) => {
  if (!value) return ''
  let text = String(value)
  if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?$/.test(text)) text += 'Z'
  const date = new Date(text)
  if (Number.isNaN(date.getTime())) return String(value)
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(
    date.getHours()
  )}:${pad(date.getMinutes())}`
}

const formatSize = (bytes) => {
  const size = Number(bytes) || 0
  if (size <= 0) return '—'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  return `${(size / 1024 / 1024).toFixed(2)} MB`
}

const loadBackup = async () => {
  loadingBackup.value = true
  try {
    const [status, records] = await Promise.all([backupApi.getConfig(), backupApi.list({ limit: 20 })])
    backup.enabled = Boolean(status.config?.enabled)
    backup.hour = status.config?.hour ?? 3
    backup.minute = status.config?.minute ?? 0
    backup.keep = status.config?.keep ?? 7
    backupMeta.scheduler = status.scheduler || {}
    backupMeta.storage = status.storage || {}
    backupRecords.value = records.items || []
  } catch (e) {
    // 非管理员或接口异常时静默处理
  } finally {
    loadingBackup.value = false
  }
}

const saveBackupConfig = async () => {
  if (!backup.enabled) {
    try {
      await ElMessageBox.confirm('停用后将不再自动备份，确认保存？', '提示', { type: 'warning' })
    } catch (e) {
      return
    }
  }
  savingBackup.value = true
  try {
    const status = await backupApi.updateConfig({ ...backup })
    backupMeta.scheduler = status.scheduler || {}
    backupMeta.storage = status.storage || {}
    ElMessage.success('备份配置已保存')
  } finally {
    savingBackup.value = false
  }
}

const runBackupNow = async () => {
  runningBackup.value = true
  try {
    const record = await backupApi.run()
    if (record.status === 'success') {
      ElMessage.success(`备份完成：${record.filename}`)
    } else {
      ElMessage.error(`备份失败：${record.message || '未知错误'}`)
    }
    await loadBackup()
  } catch (e) {
    // 错误提示已由请求拦截器统一处理
  } finally {
    runningBackup.value = false
  }
}

const downloadBackup = async (row) => {
  try {
    const blob = await backupApi.download(row.id)
    const url = URL.createObjectURL(new Blob([blob]))
    const link = document.createElement('a')
    link.href = url
    link.download = row.filename || `backup_${row.id}`
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    URL.revokeObjectURL(url)
  } catch (e) {
    // 错误提示已由请求拦截器统一处理
  }
}

onMounted(() => {
  loadSettings()
  loadDeepseekConfig()
  loadWhitelist()
  loadBackup()
})
</script>

<style scoped>
.settings-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 340px;
  gap: 16px;
  align-items: start;
}

.settings-side {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.settings-main {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.panel__icon {
  font-size: 18px;
  color: var(--brass);
}

.settings-actions {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.inline-alert {
  margin-bottom: 14px;
}

.time-picker {
  display: flex;
  gap: 8px;
}

.backup-table {
  margin-top: 16px;
}

.text-success {
  color: var(--success);
}

.text-danger {
  color: var(--seal);
}

.about-panel {
  background-image: linear-gradient(155deg, var(--tint-brass), transparent 72%);
}

.about-panel__mark {
  margin-bottom: 8px;
  font-family: var(--font-serif);
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.26em;
  color: var(--brass);
  text-transform: uppercase;
}

.about-panel__text {
  font-size: 12.5px;
  line-height: 1.85;
  color: var(--ink-muted);
}

@media (max-width: 1000px) {
  .settings-layout {
    grid-template-columns: 1fr;
  }
}
</style>
