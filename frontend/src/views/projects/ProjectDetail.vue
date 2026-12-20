<template>
  <div class="page-container" v-loading="loading">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Project Detail</p>
        <h1 class="page-title">项目详情</h1>
        <p class="page-subtitle">查看建设项目档案与历次参赛迭代记录</p>
      </div>
      <div class="page-actions">
        <el-button @click="$router.back()">返回列表</el-button>
        <el-button v-if="project" type="primary" :icon="Link" @click="linkDialogVisible = true">关联到比赛</el-button>
      </div>
    </div>

    <div v-if="loading && !project" class="detail-layout">
      <div class="detail-main">
        <section class="panel">
          <div class="panel__body">
            <div class="skeleton" style="width: 46%; height: 26px" />
            <div class="skeleton" style="width: 70%; height: 14px; margin-top: 14px" />
            <div class="skeleton" style="width: 100%; height: 90px; margin-top: 26px" />
          </div>
        </section>
      </div>
      <aside class="detail-side">
        <section class="panel">
          <div class="panel__body">
            <div class="skeleton" style="height: 120px" />
          </div>
        </section>
      </aside>
    </div>

    <div v-else-if="project" class="detail-layout">
      <div class="detail-main">
        <section class="panel project-hero">
          <div class="panel__body">
            <div class="project-hero__head">
              <div>
                <div class="project-hero__pills">
                  <span class="pill" :class="statusClass(project.status)">
                    <span class="pill__dot" />{{ project.status }}
                  </span>
                  <span v-if="project.category" class="pill pill--outline">{{ project.category }}</span>
                  <span v-if="project.source" class="pill pill--brass">{{ project.source }}</span>
                </div>
                <h2 class="project-hero__title">{{ project.title }}</h2>
                <p class="project-hero__summary">{{ project.summary || '暂无简介' }}</p>
              </div>
            </div>

            <div class="project-hero__divider" />

            <div class="project-section">
              <h3 class="project-section__title">详细描述</h3>
              <pre class="desc">{{ project.description || '暂无详细描述' }}</pre>
            </div>

            <div class="project-section">
              <h3 class="project-section__title">标签</h3>
              <div class="tag-row">
                <span v-for="t in project.tags || []" :key="t" class="chip chip--accent">{{ t }}</span>
                <span v-if="!project.tags?.length" class="text-muted" style="font-size: 13px">暂无标签</span>
              </div>
            </div>
          </div>
        </section>

        <section class="panel" style="margin-top: 16px">
          <div class="panel__head">
            <h2 class="panel__title">迭代历史</h2>
            <span class="panel__hint">{{ project.project_competitions?.length || 0 }} 次关联</span>
          </div>
          <div class="panel__body">
            <div v-if="!project.project_competitions?.length" class="empty-state" style="padding: 40px 12px">
              <div class="empty-state__mark"><el-icon><Connection /></el-icon></div>
              <p class="empty-state__title">尚未关联比赛</p>
              <p class="empty-state__desc">把项目关联到比赛，记录每一届的迭代说明与成果。</p>
              <el-button type="primary" :icon="Link" class="empty-state__action" @click="linkDialogVisible = true">
                关联到比赛
              </el-button>
            </div>
            <div v-else class="iteration-list">
              <div v-for="pc in project.project_competitions" :key="pc.id" class="iteration">
                <div class="iteration__rail">
                  <span class="iteration__dot" :class="pc.participation_type === 'teacher' ? 'is-teacher' : 'is-student'" />
                </div>
                <div class="iteration__body">
                  <div class="iteration__head">
                    <span class="iteration__title">{{ pc.competition_title }}</span>
                    <span class="pill" :class="pc.participation_type === 'teacher' ? 'pill--indigo' : 'pill--success'">
                      {{ pc.participation_type === 'teacher' ? '教师参赛' : '指导学生' }}
                    </span>
                    <el-button size="small" link type="danger" @click="unlink(pc.id)">解除关联</el-button>
                  </div>
                  <p v-if="pc.competition_start_date" class="iteration__meta">
                    比赛时间 · {{ pc.competition_start_date }}
                  </p>
                  <p v-if="pc.evolution_notes" class="iteration__notes">{{ pc.evolution_notes }}</p>
                  <p class="iteration__time">{{ formatDate(pc.created_at) }}</p>
                </div>
              </div>
            </div>
          </div>
        </section>
      </div>

      <aside class="detail-side">
        <section class="panel">
          <div class="panel__head">
            <h2 class="panel__title">档案信息</h2>
          </div>
          <div class="panel__body">
            <dl class="kv-list">
              <div class="kv">
                <dt class="kv__label">项目状态</dt>
                <dd class="kv__value">{{ project.status || '—' }}</dd>
              </div>
              <div class="kv">
                <dt class="kv__label">分类</dt>
                <dd class="kv__value">{{ project.category || '未分类' }}</dd>
              </div>
              <div class="kv">
                <dt class="kv__label">项目来源</dt>
                <dd class="kv__value">{{ project.source || '—' }}</dd>
              </div>
              <div class="kv">
                <dt class="kv__label">关联比赛</dt>
                <dd class="kv__value">{{ project.project_competitions?.length || 0 }} 场</dd>
              </div>
              <div class="kv">
                <dt class="kv__label">最近更新</dt>
                <dd class="kv__value mono-num">{{ formatDate(project.updated_at) }}</dd>
              </div>
            </dl>
          </div>
        </section>

        <section class="panel side-note">
          <div class="panel__body">
            <p class="side-note__mark">档</p>
            <p class="side-note__text">
              同一项目在不同届次中复用与迭代，都会被记录在这里，方便复盘与成果整理。
            </p>
          </div>
        </section>
      </aside>
    </div>

    <el-dialog v-model="linkDialogVisible" title="关联到比赛" width="520px">
      <el-form :model="linkForm" label-width="92px">
        <el-form-item label="比赛" required>
          <el-select v-model="linkForm.competition_id" placeholder="选择比赛" filterable style="width: 100%">
            <el-option v-for="c in competitions" :key="c.id" :label="c.title" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="复用类型">
          <el-radio-group v-model="linkForm.participation_type">
            <el-radio value="teacher">教师参赛</el-radio>
            <el-radio value="student">指导学生</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="迭代说明">
          <el-input
            v-model="linkForm.evolution_notes"
            type="textarea"
            :rows="3"
            placeholder="本版相比上版改了什么"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="linkDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="doLink">关 联</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Link, Connection } from '@element-plus/icons-vue'
import { projectApi, competitionApi } from '@/api'

const route = useRoute()
const router = useRouter()
const project = ref(null)
const loading = ref(false)
const competitions = ref([])

const linkDialogVisible = ref(false)
const linkForm = reactive({ competition_id: null, participation_type: 'teacher', evolution_notes: '' })

const load = async () => {
  loading.value = true
  try {
    project.value = await projectApi.detail(route.params.id)
  } finally {
    loading.value = false
  }
}

const loadCompetitions = async () => {
  competitions.value = await competitionApi.list()
}

const doLink = async () => {
  if (!linkForm.competition_id) {
    ElMessage.warning('请选择比赛')
    return
  }
  await projectApi.linkCompetition(project.value.id, { ...linkForm })
  ElMessage.success('已关联')
  linkDialogVisible.value = false
  Object.assign(linkForm, { competition_id: null, participation_type: 'teacher', evolution_notes: '' })
  load()
}

const unlink = async (linkId) => {
  try {
    await ElMessageBox.confirm('确认解除该关联？', '提示', { type: 'warning' })
    await projectApi.unlinkCompetition(project.value.id, linkId)
    ElMessage.success('已解除')
    load()
  } catch (e) {}
}

const statusClass = (s) => ({
  '迭代中': 'pill--success',
  '已完结': 'pill--outline',
  '已归档': 'pill--brass'
}[s] || 'pill--outline')

const formatDate = (str) => {
  if (!str) return '—'
  return new Date(str).toLocaleString('zh-CN')
}

onMounted(() => {
  load()
  loadCompetitions()
})
</script>

<style scoped>
.detail-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 320px;
  gap: 16px;
  align-items: start;
}

.project-hero__pills {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}

.project-hero__title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: clamp(22px, 2vw, 27px);
  font-weight: 700;
  line-height: 1.35;
  color: var(--ink);
}

.project-hero__summary {
  margin: 10px 0 0;
  font-size: 13.5px;
  line-height: 1.8;
  color: var(--ink-muted);
}

.project-hero__divider {
  height: 1px;
  margin: 22px 0;
  background: var(--line);
}

.project-section + .project-section {
  margin-top: 24px;
}

.project-section__title {
  display: flex;
  align-items: center;
  gap: 9px;
  margin: 0 0 12px;
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 600;
  color: var(--ink);
}

.project-section__title::before {
  content: "";
  width: 3px;
  height: 13px;
  border-radius: 2px;
  background: var(--brass);
}

.desc {
  margin: 0;
  padding: 16px 18px;
  border-radius: var(--radius);
  border: 1px solid var(--line);
  background: var(--el-fill-color-lighter);
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: 13px;
  line-height: 1.9;
  color: var(--ink-soft);
}

.tag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.iteration-list {
  display: flex;
  flex-direction: column;
}

.iteration {
  display: flex;
  gap: 14px;
}

.iteration__rail {
  display: flex;
  flex-direction: column;
  align-items: center;
  width: 10px;
  padding-top: 6px;
}

.iteration__dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: var(--indigo);
  box-shadow: 0 0 0 4px var(--tint-indigo);
  flex-shrink: 0;
}

.iteration__dot.is-student {
  background: var(--success);
  box-shadow: 0 0 0 4px var(--tint-success);
}

.iteration__rail::after {
  content: "";
  flex: 1;
  width: 1px;
  margin-top: 6px;
  background: var(--line);
}

.iteration:last-child .iteration__rail::after {
  display: none;
}

.iteration__body {
  flex: 1;
  min-width: 0;
  padding-bottom: 22px;
}

.iteration__head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.iteration__title {
  font-family: var(--font-serif);
  font-size: 14.5px;
  font-weight: 600;
  color: var(--ink);
}

.iteration__meta {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--ink-muted);
}

.iteration__notes {
  margin: 8px 0 0;
  padding: 9px 12px;
  border-left: 2px solid var(--line-strong);
  background: var(--el-fill-color-lighter);
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--ink-soft);
}

.iteration__time {
  margin: 8px 0 0;
  font-size: 11px;
  color: var(--ink-muted);
  font-variant-numeric: tabular-nums;
}

.side-note {
  margin-top: 16px;
  background-image: linear-gradient(160deg, var(--tint-brass), transparent 70%);
}

.side-note .panel__body {
  position: relative;
}

.side-note__mark {
  margin-bottom: 6px;
  font-family: var(--font-serif);
  font-size: 30px;
  line-height: 1;
  color: color-mix(in srgb, var(--brass) 38%, transparent);
}

.side-note__text {
  font-size: 12.5px;
  line-height: 1.8;
  color: var(--ink-muted);
}

@media (max-width: 1100px) {
  .detail-layout {
    grid-template-columns: 1fr;
  }
  .detail-side {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 16px;
  }
  .side-note {
    margin-top: 0;
  }
}
</style>
