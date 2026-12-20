<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Teacher Archive</p>
        <h1 class="page-title">
          教师档案
          <span class="page-title__count">{{ list.length }} 人</span>
        </h1>
        <p class="page-subtitle">独立教师名册，不绑定登录账号；管理员维护，教师可查看</p>
      </div>
      <div v-if="userStore.isAdmin" class="page-actions">
        <el-button type="primary" :icon="Plus" @click="onAdd">新增教师</el-button>
      </div>
    </div>

    <div class="toolbar">
      <el-input
        v-model="filters.keyword"
        placeholder="搜索姓名 / 部门 / 联系方式 / 研究方向"
        clearable
        style="width: 300px"
        @keyup.enter="loadList"
      />
      <el-select v-model="filters.department" placeholder="全部部门" clearable filterable style="width: 180px">
        <el-option v-for="d in departments" :key="d" :label="d" :value="d" />
      </el-select>
      <el-select v-model="filters.gender" placeholder="全部性别" clearable style="width: 120px">
        <el-option label="男" value="男" />
        <el-option label="女" value="女" />
      </el-select>
      <el-button type="primary" @click="loadList">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>
    </div>

    <div class="table-card">
      <el-table :data="list" v-loading="loading" row-key="id">
        <el-table-column type="index" label="序号" width="64" align="center" :index="(i) => i + 1" />
        <el-table-column label="姓名" width="120">
          <template #default="{ row }">
            <span class="table-title">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column label="性别" width="80" align="center">
          <template #default="{ row }">
            <span v-if="row.gender">{{ row.gender }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="工作部门" min-width="170" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.department">{{ row.department }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="联系方式" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.contact">{{ row.contact }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="研究方向" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.research_area">{{ row.research_area }}</span>
            <span v-else class="text-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column v-if="userStore.isAdmin" label="操作" width="120" fixed="right" align="right">
          <template #default="{ row }">
            <el-button size="small" link type="primary" @click="onEdit(row)">编辑</el-button>
            <el-button size="small" link type="danger" @click="onDelete(row)">删除</el-button>
          </template>
        </el-table-column>

        <template #empty>
          <div class="empty-state">
            <div class="empty-state__mark"><el-icon><School /></el-icon></div>
            <p class="empty-state__title">暂无教师档案</p>
            <p class="empty-state__desc">登记教师的基础信息后，可在此统一检索与筛选。</p>
            <el-button
              v-if="userStore.isAdmin"
              type="primary"
              :icon="Plus"
              class="empty-state__action"
              @click="onAdd"
            >
              新增教师
            </el-button>
          </div>
        </template>
      </el-table>
    </div>

    <el-dialog
      v-model="formVisible"
      :title="editing ? '编辑教师档案' : '新增教师档案'"
      width="560px"
      :close-on-click-modal="false"
    >
      <el-form ref="formRef" :model="form" :rules="rules" label-width="92px">
        <el-row :gutter="16">
          <el-col :xs="24" :sm="12">
            <el-form-item label="姓名" prop="name">
              <el-input v-model="form.name" placeholder="教师姓名" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="性别">
              <el-select v-model="form.gender" placeholder="请选择" clearable style="width: 100%">
                <el-option label="男" value="男" />
                <el-option label="女" value="女" />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="工作部门">
              <el-input v-model="form.department" placeholder="如：计算机学院" />
            </el-form-item>
          </el-col>
          <el-col :xs="24" :sm="12">
            <el-form-item label="联系方式">
              <el-input v-model="form.contact" placeholder="手机 / 邮箱 / 办公电话" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="研究方向">
          <el-input v-model="form.research_area" type="textarea" :rows="2" placeholder="如：人工智能、数据安全" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="onSubmit">保 存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, School } from '@element-plus/icons-vue'
import { teacherProfileApi } from '@/api'
import { useUserStore } from '@/store/user'

const userStore = useUserStore()
const list = ref([])
const departments = ref([])
const loading = ref(false)
const formVisible = ref(false)
const editing = ref(null)
const formRef = ref()
const saving = ref(false)

const filters = reactive({
  keyword: '',
  department: '',
  gender: ''
})

const form = reactive({
  name: '',
  gender: '',
  department: '',
  contact: '',
  research_area: ''
})

const rules = {
  name: [{ required: true, message: '请输入教师姓名', trigger: 'blur' }]
}

const loadList = async () => {
  loading.value = true
  try {
    list.value = await teacherProfileApi.list({
      keyword: filters.keyword || undefined,
      department: filters.department || undefined,
      gender: filters.gender || undefined
    })
  } finally {
    loading.value = false
  }
}

const loadDepartments = async () => {
  try {
    departments.value = await teacherProfileApi.departments()
  } catch (e) {}
}

const resetFilters = () => {
  filters.keyword = ''
  filters.department = ''
  filters.gender = ''
  loadList()
}

const resetForm = () => {
  Object.assign(form, {
    name: '',
    gender: '',
    department: '',
    contact: '',
    research_area: ''
  })
}

const onAdd = () => {
  editing.value = null
  resetForm()
  formVisible.value = true
}

const onEdit = (row) => {
  editing.value = row
  Object.assign(form, {
    name: row.name,
    gender: row.gender || '',
    department: row.department || '',
    contact: row.contact || '',
    research_area: row.research_area || ''
  })
  formVisible.value = true
}

const onSubmit = async () => {
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    saving.value = true
    try {
      const payload = {
        name: form.name.trim(),
        gender: form.gender || null,
        department: form.department || null,
        contact: form.contact || null,
        research_area: form.research_area || null
      }
      if (editing.value) {
        await teacherProfileApi.update(editing.value.id, payload)
        ElMessage.success('已更新')
      } else {
        await teacherProfileApi.create(payload)
        ElMessage.success('已创建')
      }
      formVisible.value = false
      loadList()
      loadDepartments()
    } catch (e) {
      // 错误提示由请求拦截器处理
    } finally {
      saving.value = false
    }
  })
}

const onDelete = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除教师「${row.name}」的档案？`, '提示', { type: 'warning' })
    await teacherProfileApi.remove(row.id)
    ElMessage.success('已删除')
    loadList()
    loadDepartments()
  } catch (e) {}
}

onMounted(() => {
  loadList()
  loadDepartments()
})
</script>
