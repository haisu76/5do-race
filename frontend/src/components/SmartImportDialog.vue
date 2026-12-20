<template>
  <el-dialog
    :model-value="modelValue"
    title="智能导入"
    width="780px"
    :close-on-click-modal="false"
    @update:model-value="(v) => emit('update:modelValue', v)"
    @open="onOpen"
  >
    <div class="smart-import">
      <div class="smart-import__row">
        <span class="smart-import__label">写入位置</span>
        <el-radio-group v-model="target" :disabled="parsing || saving" @change="onTargetChange">
          <el-radio-button value="reference">参考项目</el-radio-button>
          <el-radio-button value="project">建设项目</el-radio-button>
        </el-radio-group>
        <span class="smart-import__note">解析结果先预览，确认后才写入</span>
      </div>

      <el-alert
        v-if="statusLoaded && !status.ready"
        class="smart-import__alert"
        :title="status.message || '智能导入暂不可用'"
        type="warning"
        :closable="false"
        show-icon
      />
      <el-alert
        v-else-if="statusLoaded"
        class="smart-import__alert"
        :title="`DeepSeek 已就绪（${status.model}）：上传文件或粘贴网址，解析后可修改再写入`"
        type="info"
        :closable="false"
        show-icon
      />

      <el-tabs v-model="mode" class="smart-import__tabs">
        <el-tab-pane label="上传文件" name="file">
          <el-upload
            ref="uploadRef"
            drag
            :auto-upload="false"
            :limit="1"
            :disabled="parsing || saving"
            accept=".pdf,.docx,.docm,.xlsx,.xlsm,.txt,.md,.csv,.pptx"
            :on-change="onFileChange"
            :on-remove="onFileRemove"
            :on-exceed="onExceed"
          >
            <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
            <div class="el-upload__text">将资料拖拽到此处，或<em>点击选择</em></div>
            <template #tip>
              <div class="el-upload__tip">
                支持 PDF / Word(.docx) / Excel(.xlsx) / PPT(.pptx) / TXT，单文件不超过 10MB；图片需要 OCR，暂不支持
              </div>
            </template>
          </el-upload>
          <div v-if="selectedFile" class="smart-import__file">
            <span class="chip">{{ selectedFile.name }}</span>
            <span class="text-muted">{{ fileSizeText }}</span>
          </div>
        </el-tab-pane>
        <el-tab-pane label="粘贴网址" name="url">
          <el-input
            v-model="url"
            placeholder="https://example.com/news/xxx"
            clearable
            :disabled="parsing || saving"
            @keyup.enter="onParse"
          />
          <p class="field-tip">
            抓取网页正文（超时 15 秒，大小上限 2MB）；需要登录或由脚本动态渲染的页面可能取不到正文。
          </p>
        </el-tab-pane>
      </el-tabs>

      <div class="smart-import__actions">
        <el-button type="primary" :loading="parsing" :disabled="!canParse || !status.ready" @click="onParse">
          {{ preview ? '重新解析' : '解析并预览' }}
        </el-button>
        <span v-if="parseError" class="smart-import__error">{{ parseError }}</span>
      </div>

      <div v-if="preview" class="smart-import__preview">
        <div class="preview-head">
          <span class="preview-head__title">解析预览</span>
          <span class="chip">{{ preview.source_type === 'file' ? '文件' : '网址' }} · {{ preview.source_name }}</span>
          <span class="chip">正文 {{ preview.text_length }} 字</span>
        </div>

        <el-alert
          v-for="(item, idx) in preview.warnings"
          :key="idx"
          class="smart-import__alert"
          :title="item"
          type="warning"
          :closable="false"
          show-icon
        />

        <div v-if="metaChips.length" class="preview-meta">
          <span class="preview-meta__label">识别信息</span>
          <span v-for="item in metaChips" :key="item.label" class="chip">{{ item.label }}：{{ item.value }}</span>
        </div>

        <p v-if="preview.text_preview" class="preview-text">正文开头：{{ preview.text_preview }}…</p>

        <el-form label-width="88px" class="preview-form">
          <el-form-item label="项目名称" required>
            <el-input v-model="form.title" maxlength="200" show-word-limit placeholder="请确认或修改项目名称" />
          </el-form-item>

          <template v-if="target === 'project'">
            <el-form-item label="简介">
              <el-input v-model="form.summary" type="textarea" :rows="2" placeholder="一句话说明项目做了什么" />
            </el-form-item>
            <el-form-item label="详细描述">
              <el-input v-model="form.description" type="textarea" :rows="4" placeholder="技术方案、分工、成果等" />
            </el-form-item>
            <el-row :gutter="16">
              <el-col :xs="24" :sm="8">
                <el-form-item label="分类">
                  <el-input v-model="form.category" placeholder="如：AI、Web" />
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="8">
                <el-form-item label="状态">
                  <el-select v-model="form.status" style="width: 100%">
                    <el-option label="迭代中" value="迭代中" />
                    <el-option label="已完结" value="已完结" />
                    <el-option label="已归档" value="已归档" />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="8">
                <el-form-item label="来源">
                  <el-select v-model="form.source" clearable style="width: 100%">
                    <el-option label="教师参赛" value="教师参赛" />
                    <el-option label="指导学生" value="指导学生" />
                    <el-option label="独立创建" value="独立创建" />
                    <el-option label="参考项目提升" value="参考项目提升" />
                  </el-select>
                </el-form-item>
              </el-col>
            </el-row>
          </template>

          <template v-else>
            <el-form-item label="描述">
              <el-input v-model="form.description" type="textarea" :rows="4" placeholder="核心思路、可借鉴之处" />
            </el-form-item>
            <el-form-item label="项目来源">
              <el-input v-model="form.source" maxlength="500" placeholder="赛事名称 / 论文 / 网站" />
            </el-form-item>
            <el-row :gutter="16">
              <el-col :xs="24" :sm="12">
                <el-form-item label="时间">
                  <el-input v-model="form.source_date" maxlength="50" placeholder="如：2024-03、2024年" />
                </el-form-item>
              </el-col>
              <el-col :xs="24" :sm="12">
                <el-form-item label="分类">
                  <el-input v-model="form.category" placeholder="如：AI、Web" />
                </el-form-item>
              </el-col>
            </el-row>
          </template>

          <el-form-item label="标签">
            <el-input v-model="form.tagsInput" placeholder="多个标签用逗号分隔，如：CV,检测,Transformer" />
          </el-form-item>
        </el-form>
      </div>
    </div>

    <template #footer>
      <el-button @click="close">取消</el-button>
      <el-button type="primary" :loading="saving" :disabled="!preview" @click="onConfirm">
        确认写入{{ target === 'reference' ? '参考项目' : '建设项目' }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { aiImportApi } from '@/api'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  defaultTarget: { type: String, default: 'reference' }
})
const emit = defineEmits(['update:modelValue', 'imported'])

const MAX_FILE_BYTES = 10 * 1024 * 1024
const FILE_EXTENSIONS = ['.pdf', '.docx', '.docm', '.xlsx', '.xlsm', '.txt', '.md', '.markdown', '.csv', '.pptx']
const IMAGE_EXTENSIONS = ['.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp', '.tif', '.tiff']

const mode = ref('file')
const target = ref('reference')
const status = ref({ ready: false, enabled: false, configured: false, model: '', message: '' })
const statusLoaded = ref(false)
const uploadRef = ref(null)
const selectedFile = ref(null)
const url = ref('')
const parsing = ref(false)
const saving = ref(false)
const parseError = ref('')
const preview = ref(null)

const form = reactive({
  title: '',
  summary: '',
  description: '',
  source: '',
  source_date: '',
  category: '',
  status: '迭代中',
  tagsInput: ''
})

const normalizeKey = (name) => {
  const lower = String(name || '').toLowerCase()
  const idx = lower.lastIndexOf('.')
  return idx >= 0 ? lower.slice(idx) : ''
}

const fileSizeText = computed(() => {
  if (!selectedFile.value) return ''
  const size = selectedFile.value.size || 0
  return size >= 1024 * 1024 ? `${(size / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(size / 1024))} KB`
})

const canParse = computed(() => {
  if (mode.value === 'file') return Boolean(selectedFile.value)
  return Boolean(url.value.trim())
})

const metaChips = computed(() => {
  const meta = preview.value?.meta || {}
  const chips = []
  if (meta.competition_name) chips.push({ label: '赛事', value: meta.competition_name })
  if (meta.year) chips.push({ label: '年份', value: meta.year })
  if (meta.team) chips.push({ label: '团队', value: meta.team })
  if (meta.leader) chips.push({ label: '负责人', value: meta.leader })
  if (meta.tech_points?.length) chips.push({ label: '技术点', value: meta.tech_points.join('、') })
  return chips
})

const resetForm = () => {
  Object.assign(form, {
    title: '',
    summary: '',
    description: '',
    source: '',
    source_date: '',
    category: '',
    status: '迭代中',
    tagsInput: ''
  })
}

const clearFile = () => {
  selectedFile.value = null
  uploadRef.value?.clearFiles?.()
}

const onOpen = () => {
  mode.value = 'file'
  target.value = props.defaultTarget === 'project' ? 'project' : 'reference'
  clearFile()
  url.value = ''
  preview.value = null
  parseError.value = ''
  parsing.value = false
  saving.value = false
  resetForm()
  loadStatus()
}

const loadStatus = async () => {
  statusLoaded.value = false
  try {
    status.value = await aiImportApi.status()
  } catch (e) {
    status.value = {
      ready: false,
      enabled: false,
      configured: false,
      model: '',
      message: '无法获取智能导入状态，请刷新页面后重试'
    }
  } finally {
    statusLoaded.value = true
  }
}

const onTargetChange = () => {
  preview.value = null
  parseError.value = ''
  resetForm()
}

const onFileChange = (uploadFile) => {
  const raw = uploadFile?.raw
  if (!raw) return
  const ext = normalizeKey(raw.name)
  if (IMAGE_EXTENSIONS.includes(ext)) {
    ElMessage.warning('图片需要 OCR 文字识别，当前暂不支持；请上传 PDF / Word / 文本，或粘贴包含正文的网址')
    clearFile()
    return
  }
  if (!FILE_EXTENSIONS.includes(ext)) {
    ElMessage.warning('暂不支持该文件格式，请上传 PDF / Word / Excel / PPT / TXT')
    clearFile()
    return
  }
  if (raw.size > MAX_FILE_BYTES) {
    ElMessage.warning('文件超过 10MB 上限，请压缩或拆分后上传')
    clearFile()
    return
  }
  selectedFile.value = raw
  preview.value = null
  parseError.value = ''
}

const onFileRemove = () => {
  selectedFile.value = null
  preview.value = null
  parseError.value = ''
}

const onExceed = () => {
  ElMessage.warning('一次只能解析一个文件，请先移除已选文件')
}

const applyFields = (fields) => {
  resetForm()
  form.title = fields.title || ''
  form.summary = fields.summary || ''
  form.description = fields.description || ''
  form.source = fields.source || ''
  form.source_date = fields.source_date || ''
  form.category = fields.category || ''
  form.status = fields.status || '迭代中'
  form.tagsInput = (fields.tags || []).join('，')
}

const onParse = async () => {
  if (!status.value.ready) {
    parseError.value = status.value.message || '智能导入暂未配置'
    return
  }
  const data = new FormData()
  data.append('target', target.value)
  if (mode.value === 'file') {
    if (!selectedFile.value) {
      parseError.value = '请先选择文件'
      return
    }
    data.append('file', selectedFile.value)
  } else {
    const value = url.value.trim()
    if (!value) {
      parseError.value = '请填写网址'
      return
    }
    data.append('url', value)
  }

  parsing.value = true
  parseError.value = ''
  preview.value = null
  try {
    const result = await aiImportApi.preview(data)
    preview.value = result
    applyFields(result.fields || {})
  } catch (e) {
    parseError.value = e?.response?.data?.detail || '解析失败，请稍后重试'
  } finally {
    parsing.value = false
  }
}

const splitTags = () =>
  form.tagsInput
    .split(/[,，]/)
    .map((item) => item.trim())
    .filter(Boolean)

const onConfirm = async () => {
  const title = form.title.trim()
  if (!title) {
    ElMessage.warning('请填写项目名称')
    return
  }
  const fields =
    target.value === 'reference'
      ? {
          title,
          description: form.description || null,
          source: form.source || null,
          source_date: form.source_date || null,
          category: form.category || null,
          tags: splitTags()
        }
      : {
          title,
          summary: form.summary || null,
          description: form.description || null,
          category: form.category || null,
          tags: splitTags(),
          status: form.status,
          source: form.source || null
        }

  saving.value = true
  try {
    const result = await aiImportApi.confirm({ target: target.value, fields })
    ElMessage.success(`已写入${target.value === 'reference' ? '参考项目' : '建设项目'}：${result.title}`)
    emit('imported', result)
    close()
  } finally {
    saving.value = false
  }
}

const close = () => emit('update:modelValue', false)
</script>

<style scoped>
.smart-import__row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 12px;
}

.smart-import__label {
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
}

.smart-import__note {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.smart-import__alert {
  margin-bottom: 12px;
}

.smart-import__tabs {
  margin-bottom: 4px;
}

.smart-import__file {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  font-size: 12px;
}

.smart-import__actions {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 4px 0 12px;
}

.smart-import__error {
  flex: 1;
  font-size: 12px;
  line-height: 1.6;
  color: var(--el-color-danger);
}

.smart-import__preview {
  margin-top: 8px;
  padding-top: 14px;
  border-top: 1px dashed var(--line-strong);
}

.preview-head {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}

.preview-head__title {
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 600;
}

.preview-meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 10px;
}

.preview-meta__label {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--brass);
}

.preview-text {
  margin-bottom: 12px;
  padding: 8px 10px;
  border-radius: var(--radius);
  background: var(--el-fill-color-lighter);
  font-size: 11.5px;
  line-height: 1.7;
  color: var(--ink-muted);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.preview-form {
  margin-top: 4px;
}
</style>
