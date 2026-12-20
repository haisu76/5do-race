<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">My Entries</p>
        <h1 class="page-title">
          我的参赛
          <span class="page-title__count">{{ filtered.length }} 次</span>
        </h1>
        <p class="page-subtitle">汇总您本人参加的比赛与队伍角色</p>
      </div>
      <div class="page-actions">
        <el-button :icon="Trophy" @click="$router.push('/competitions')">去教师赛事参与</el-button>
      </div>
    </div>

    <div class="toolbar">
      <el-input v-model="keyword" placeholder="搜索比赛名称" clearable style="width: 240px" />
    </div>

    <div v-if="!filtered.length" class="panel">
      <div class="empty-state">
        <div class="empty-state__mark"><el-icon><Medal /></el-icon></div>
        <p class="empty-state__title">暂无参赛记录</p>
        <p class="empty-state__desc">在「教师赛事」中点击「参与」，即可把您的参赛经历归档到这里。</p>
        <el-button type="primary" class="empty-state__action" @click="$router.push('/competitions')">
          前往教师赛事
        </el-button>
      </div>
    </div>

    <div v-else class="card-grid">
      <article
        v-for="item in filtered"
        :key="item.id"
        class="record-card"
      >
        <div class="record-card__head">
          <span class="pill pill--indigo">{{ item.role }}</span>
          <span v-if="item.competition_status" class="pill" :class="statusClass(item.competition_status)">
            <span class="pill__dot" />{{ item.competition_status }}
          </span>
        </div>

        <h3 class="record-card__title" :title="item.competition_title">
          {{ item.competition_title || '未命名比赛' }}
        </h3>

        <div class="record-card__meta">
          <el-icon><Calendar /></el-icon>
          <span>{{ formatDate(item.competition_start_date) }}</span>
        </div>
        <div v-if="item.team_name" class="record-card__meta">
          <el-icon><User /></el-icon>
          <span>队伍 · {{ item.team_name }}</span>
        </div>
        <div v-if="item.track_name" class="record-card__meta">
          <el-icon><Flag /></el-icon>
          <span>赛道 · {{ item.track_name }}</span>
        </div>
        <div v-if="item.preliminary_result || item.final_result" class="record-card__meta">
          <el-icon><TrendCharts /></el-icon>
          <span>预赛 {{ item.preliminary_result || '—' }} · 决赛 {{ item.final_result || '—' }}</span>
        </div>
        <p v-if="item.result_notes" class="record-card__desc">{{ item.result_notes }}</p>

        <div class="record-card__foot">
          <span class="record-no">记录编号 {{ String(item.id).padStart(4, '0') }}</span>
          <div class="record-card__actions">
            <el-button size="small" link type="primary" @click="onEdit(item)">编辑</el-button>
            <el-button size="small" link type="danger" @click="onDelete(item)">删除</el-button>
          </div>
        </div>
      </article>
    </div>

    <el-dialog v-model="editVisible" title="编辑参赛记录" width="540px">
      <el-form :model="editForm" label-width="92px">
        <el-form-item label="参赛角色">
          <el-radio-group v-model="editForm.role">
            <el-radio value="队长">队长</el-radio>
            <el-radio value="队员">队员</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="队伍名称">
          <el-input v-model="editForm.team_name" placeholder="如：智能计算团队" />
        </el-form-item>
        <el-form-item label="赛道名称">
          <el-input v-model="editForm.track_name" placeholder="如：人工智能赛道" />
        </el-form-item>
        <el-form-item label="最终成绩">
          <div class="result-grid">
            <el-input v-model="editForm.preliminary_result" placeholder="预赛成绩，如：第 3 名 / 85 分">
              <template #prepend>预赛</template>
            </el-input>
            <el-input v-model="editForm.final_result" placeholder="决赛成绩，如：一等奖 / 92 分">
              <template #prepend>决赛</template>
            </el-input>
          </div>
        </el-form-item>
        <el-form-item label="成绩备注">
          <el-input v-model="editForm.result_notes" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" @click="saveEdit">保 存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Calendar, User, Flag, TrendCharts, Trophy, Medal } from '@element-plus/icons-vue'
import { teacherCompetitionApi } from '@/api'
import { competitionStatusClass as statusClass } from '@/constants/competitionStatus'

const list = ref([])
const keyword = ref('')

const editVisible = ref(false)
const editForm = ref({ id: null, role: '队员', team_name: '', track_name: '', preliminary_result: '', final_result: '', result_notes: '' })

const loadList = async () => {
  list.value = await teacherCompetitionApi.list({ mine: true })
}

const filtered = computed(() => {
  let arr = list.value
  if (keyword.value) {
    arr = arr.filter(i => (i.competition_title || '').includes(keyword.value))
  }
  return arr
})

const formatDate = (str) => {
  if (!str) return '时间未填写'
  return new Date(str).toLocaleDateString('zh-CN')
}

const onEdit = (row) => {
  editForm.value = { ...row }
  editVisible.value = true
}

const saveEdit = async () => {
  await teacherCompetitionApi.update(editForm.value.id, {
    role: editForm.value.role,
    team_name: editForm.value.team_name,
    track_name: editForm.value.track_name || null,
    preliminary_result: editForm.value.preliminary_result || null,
    final_result: editForm.value.final_result || null,
    result_notes: editForm.value.result_notes
  })
  ElMessage.success('已更新')
  editVisible.value = false
  loadList()
}

const onDelete = async (row) => {
  try {
    await ElMessageBox.confirm('确认删除此参赛记录？', '提示', { type: 'warning' })
    await teacherCompetitionApi.remove(row.id)
    ElMessage.success('已删除')
    loadList()
  } catch (e) {}
}

onMounted(loadList)
</script>

<style scoped>
.record-card__title {
  min-height: 2.9em;
}

.record-no {
  font-size: 11px;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
  font-variant-numeric: tabular-nums;
}

.result-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  width: 100%;
}

.result-grid .el-input {
  flex: 1 1 180px;
}
</style>
