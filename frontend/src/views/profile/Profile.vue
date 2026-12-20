<template>
  <div class="page-container">
    <div class="page-head">
      <div class="page-head__main">
        <p class="eyebrow">Profile</p>
        <h1 class="page-title">个人中心</h1>
        <p class="page-subtitle">查看账号信息并维护登录密码</p>
      </div>
    </div>

    <div class="profile-layout">
      <section class="panel identity">
        <div class="identity__banner">
          <span class="identity__watermark">档</span>
        </div>
        <div class="panel__body identity__body">
          <el-avatar :size="76" class="identity__avatar">
            {{ (userStore.user?.name || 'U').charAt(0) }}
          </el-avatar>
          <h2 class="identity__name">{{ userStore.user?.name }}</h2>
          <span class="pill" :class="userStore.isAdmin ? 'pill--seal' : 'pill--indigo'">
            {{ userStore.isAdmin ? '管理员' : '教师' }}
          </span>

          <div class="identity__divider" />

          <dl class="kv-list">
            <div class="kv">
              <dt class="kv__label">登录账号</dt>
              <dd class="kv__value mono-num">{{ userStore.user?.username || '—' }}</dd>
            </div>
            <div class="kv">
              <dt class="kv__label">邮箱</dt>
              <dd class="kv__value">{{ userStore.user?.email || '未设置' }}</dd>
            </div>
            <div class="kv">
              <dt class="kv__label">手机</dt>
              <dd class="kv__value mono-num">{{ userStore.user?.phone || '未设置' }}</dd>
            </div>
          </dl>
        </div>
      </section>

      <section class="panel">
        <div class="panel__head">
          <h2 class="panel__title">修改密码</h2>
          <span class="panel__hint">修改后需重新登录</span>
        </div>
        <div class="panel__body">
          <el-form :model="form" :rules="rules" ref="formRef" label-position="top" class="password-form">
            <el-form-item label="原密码" prop="old_password">
              <el-input v-model="form.old_password" type="password" show-password placeholder="请输入当前密码" />
            </el-form-item>
            <el-form-item label="新密码" prop="new_password">
              <el-input v-model="form.new_password" type="password" show-password placeholder="至少 8 位" />
            </el-form-item>
            <el-form-item label="确认新密码" prop="confirm">
              <el-input v-model="form.confirm" type="password" show-password placeholder="再次输入新密码" />
            </el-form-item>

            <div class="security-tip">
              <el-icon><Lock /></el-icon>
              <span>建议使用字母、数字与符号组合，并定期更换密码。</span>
            </div>

            <el-form-item style="margin-bottom: 0; margin-top: 20px">
              <el-button type="primary" @click="onSubmit">提交修改</el-button>
            </el-form-item>
          </el-form>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Lock } from '@element-plus/icons-vue'
import { userApi } from '@/api'
import { useUserStore } from '@/store/user'

const userStore = useUserStore()
const formRef = ref()
const form = reactive({ old_password: '', new_password: '', confirm: '' })

const rules = {
  old_password: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 8, message: '至少 8 位', trigger: 'blur' }
  ],
  confirm: [
    { required: true, message: '请确认新密码', trigger: 'blur' },
    {
      validator: (rule, value, cb) => {
        if (value !== form.new_password) cb(new Error('两次密码不一致'))
        else cb()
      },
      trigger: 'blur'
    }
  ]
}

const onSubmit = async () => {
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    await userApi.changePassword({
      old_password: form.old_password,
      new_password: form.new_password
    })
    ElMessage.success('密码已修改，请重新登录')
    userStore.logout()
    setTimeout(() => location.href = '/login', 1000)
  })
}
</script>

<style scoped>
.profile-layout {
  display: grid;
  grid-template-columns: 340px minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}

.identity {
  overflow: hidden;
}

.identity__banner {
  position: relative;
  height: 96px;
  background: linear-gradient(150deg, #203955 0%, #15273b 62%, #0f1b29 100%);
  overflow: hidden;
}

.identity__watermark {
  position: absolute;
  right: 14px;
  bottom: -30px;
  font-family: var(--font-serif);
  font-size: 120px;
  line-height: 1;
  color: rgba(255, 255, 255, 0.07);
}

.identity__body {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding-top: 0;
}

.identity__avatar {
  position: relative;
  z-index: 2;
  margin-top: -38px;
  background: var(--indigo);
  color: #fff;
  font-family: var(--font-serif);
  font-size: 30px;
  border: 4px solid var(--card);
  box-shadow: var(--shadow-sm);
}

html.dark .identity__avatar {
  color: #10161f;
}

.identity__name {
  margin: 12px 0 8px;
  font-family: var(--font-serif);
  font-size: 20px;
  font-weight: 700;
  color: var(--ink);
}

.identity__divider {
  width: 100%;
  height: 1px;
  margin: 20px 0;
  background: var(--line);
}

.identity__body .kv {
  grid-template-columns: 64px 1fr;
  width: 100%;
}

.identity__body .kv__value {
  font-size: 12.5px;
}

.password-form {
  max-width: 440px;
}

.security-tip {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 11px 14px;
  border: 1px dashed var(--line-strong);
  border-radius: var(--radius);
  background: var(--tint-indigo);
  font-size: 12px;
  line-height: 1.6;
  color: var(--ink-muted);
}

.security-tip .el-icon {
  margin-top: 2px;
  color: var(--indigo);
  flex-shrink: 0;
}

@media (max-width: 1000px) {
  .profile-layout {
    grid-template-columns: 1fr;
  }
}
</style>
