<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">User Management</p>
        <h1 class="page-title">
          用户管理
          <span class="page-title__count">{{ list.length }} 人</span>
        </h1>
        <p class="page-subtitle">管理教师与管理员账号、角色及启用状态</p>
      </div>
      <div class="page-actions">
        <el-button type="primary" :icon="Plus" @click="onAdd">新增用户</el-button>
      </div>
    </div>

    <div class="toolbar">
      <el-input v-model="filters.keyword" placeholder="搜索用户名 / 姓名" clearable style="width: 240px" @keyup.enter="loadList" />
      <el-select v-model="filters.role" placeholder="全部角色" clearable style="width: 140px">
        <el-option label="管理员" value="admin" />
        <el-option label="教师" value="teacher" />
      </el-select>
      <el-button type="primary" @click="loadList">查询</el-button>
      <el-button @click="resetFilters">重置</el-button>
    </div>

    <div class="table-card">
      <el-table :data="list" v-loading="loading">
        <el-table-column type="index" label="序号" width="62" align="center" />
        <el-table-column label="用户" min-width="200">
          <template #default="{ row }">
            <div class="user-cell">
              <span class="user-cell__avatar" :class="{ 'is-admin': row.role === 'admin' }">
                {{ (row.name || row.username || 'U').charAt(0) }}
              </span>
              <span class="user-cell__text">
                <strong>{{ row.name }}</strong>
                <small>@{{ row.username }}</small>
              </span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="角色" width="110">
          <template #default="{ row }">
            <span v-if="row.role === 'admin'" class="pill pill--seal">管理员</span>
            <span v-else class="pill pill--indigo">教师</span>
          </template>
        </el-table-column>
        <el-table-column prop="email" label="邮箱" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">{{ row.email || '—' }}</template>
        </el-table-column>
        <el-table-column prop="phone" label="手机" width="140">
          <template #default="{ row }">
            <span class="mono-num">{{ row.phone || '—' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="104">
          <template #default="{ row }">
            <span v-if="row.is_active" class="pill pill--success"><span class="pill__dot" />启用</span>
            <span v-else class="pill pill--outline">已禁用</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="150" fixed="right" align="right">
          <template #default="{ row }">
            <el-button size="small" link type="primary" @click="onEdit(row)">编辑</el-button>
            <el-button size="small" link type="danger" :disabled="row.id === currentUserId" @click="onDelete(row)">删除</el-button>
          </template>
        </el-table-column>

        <template #empty>
          <div class="empty-state">
            <div class="empty-state__mark"><el-icon><Avatar /></el-icon></div>
            <p class="empty-state__title">没有匹配的用户</p>
            <p class="empty-state__desc">尝试调整搜索条件，或新增一个教师账号。</p>
            <el-button type="primary" :icon="Plus" class="empty-state__action" @click="onAdd">新增用户</el-button>
          </div>
        </template>
      </el-table>
    </div>

    <el-dialog v-model="formVisible" :title="editing ? '编辑用户' : '新增用户'" width="560px">
      <el-form :model="form" :rules="rules" ref="formRef" label-width="88px">
        <div class="form-section">
          <h3 class="form-section__title">账号信息</h3>
          <el-form-item label="用户名" prop="username">
            <el-input v-model="form.username" :disabled="!!editing" placeholder="登录账号，创建后不可修改" />
          </el-form-item>
          <el-form-item label="姓名" prop="name">
            <el-input v-model="form.name" placeholder="真实姓名" />
          </el-form-item>
          <el-form-item label="密码" :prop="editing ? '' : 'password'">
            <el-input v-model="form.password" :placeholder="editing ? '留空则不修改' : '至少 8 位'" show-password />
          </el-form-item>
          <el-form-item label="角色" prop="role">
            <el-radio-group v-model="form.role">
              <el-radio value="teacher">教师</el-radio>
              <el-radio value="admin">管理员</el-radio>
            </el-radio-group>
          </el-form-item>
        </div>

        <div class="form-section" style="margin-bottom: 0">
          <h3 class="form-section__title">联系方式</h3>
          <el-row :gutter="16">
            <el-col :xs="24" :sm="14">
              <el-form-item label="邮箱">
                <el-input v-model="form.email" placeholder="name@university.edu.cn" />
              </el-form-item>
            </el-col>
            <el-col :xs="24" :sm="10">
              <el-form-item label="手机">
                <el-input v-model="form.phone" />
              </el-form-item>
            </el-col>
          </el-row>
          <el-form-item v-if="editing" label="启用">
            <el-switch v-model="form.is_active" />
            <span class="field-tip" style="margin: 0 0 0 10px">关闭后该用户将无法登录</span>
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="formVisible = false">取消</el-button>
        <el-button type="primary" @click="onSubmit">保 存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Avatar } from '@element-plus/icons-vue'
import { userApi } from '@/api'
import { useUserStore } from '@/store/user'

const userStore = useUserStore()
const currentUserId = ref(userStore.user?.id)
const list = ref([])
const loading = ref(false)
const filters = reactive({ keyword: '', role: '' })

const formVisible = ref(false)
const editing = ref(null)
const formRef = ref()
const form = reactive({
  username: '',
  name: '',
  password: '',
  role: 'teacher',
  email: '',
  phone: '',
  is_active: true
})

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  password: [{ required: true, min: 8, message: '密码至少 8 位', trigger: 'blur' }],
  role: [{ required: true, message: '请选择角色', trigger: 'change' }]
}

const loadList = async () => {
  loading.value = true
  try {
    list.value = await userApi.list({
      keyword: filters.keyword || undefined,
      role: filters.role || undefined
    })
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  filters.keyword = ''
  filters.role = ''
  loadList()
}

const onAdd = () => {
  editing.value = null
  Object.assign(form, {
    username: '', name: '', password: '',
    role: 'teacher', email: '', phone: '', is_active: true
  })
  formVisible.value = true
}

const onEdit = (row) => {
  editing.value = row
  Object.assign(form, {
    username: row.username, name: row.name, password: '',
    role: row.role, email: row.email || '', phone: row.phone || '',
    is_active: row.is_active
  })
  formVisible.value = true
}

const onDelete = async (row) => {
  try {
    await ElMessageBox.confirm(`确认删除用户「${row.name}」？`, '提示', { type: 'warning' })
    await userApi.remove(row.id)
    ElMessage.success('已删除')
    loadList()
  } catch (e) {}
}

const onSubmit = async () => {
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    if (editing.value) {
      const payload = {
        name: form.name,
        role: form.role,
        email: form.email || null,
        phone: form.phone || null,
        is_active: form.is_active
      }
      if (form.password) payload.password = form.password
      await userApi.update(editing.value.id, payload)
      ElMessage.success('已更新')
    } else {
      await userApi.create({
        username: form.username,
        name: form.name,
        password: form.password,
        role: form.role,
        email: form.email || null,
        phone: form.phone || null
      })
      ElMessage.success('已创建')
    }
    formVisible.value = false
    loadList()
  })
}

onMounted(loadList)
</script>

<style scoped>
.user-cell {
  display: flex;
  align-items: center;
  gap: 10px;
}

.user-cell__avatar {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--tint-indigo);
  color: var(--indigo);
  font-family: var(--font-serif);
  font-size: 14px;
  font-weight: 600;
  flex-shrink: 0;
}

.user-cell__avatar.is-admin {
  background: var(--tint-seal);
  color: var(--seal);
}

.user-cell__text {
  display: flex;
  flex-direction: column;
  line-height: 1.35;
  min-width: 0;
}

.user-cell__text strong {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink);
}

.user-cell__text small {
  font-size: 11.5px;
  color: var(--ink-muted);
}
</style>
