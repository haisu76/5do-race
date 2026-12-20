<template>
  <div class="login-page">
    <button class="theme-toggle" type="button" @click="themeStore.toggle()">
      <el-icon><Sunny v-if="themeStore.isDark" /><Moon v-else /></el-icon>
    </button>

    <aside class="brand-panel">
      <div class="brand-watermark">竞</div>
      <div class="brand-content">
        <div class="brand-mark">竞</div>
        <p class="brand-eyebrow">Competition Archive</p>
        <h1 class="brand-title">竞赛项目管理平台</h1>
        <p class="brand-sub">高校教师团队协作 · 赛事与项目档案库</p>
        <div class="brand-rule" />
        <ul class="brand-points">
          <li>
            <span class="point-index">01</span>
            赛事信息一处归档，初赛决赛节点清晰
          </li>
          <li>
            <span class="point-index">02</span>
            教师参赛与指导学生分列，成果可追溯
          </li>
          <li>
            <span class="point-index">03</span>
            建设项目与参考资料沉淀，支持迭代复用
          </li>
        </ul>
      </div>
      <div class="brand-foot">
        <span>档案编号 · 5DO-ARCHIVE</span>
        <span class="brand-foot__seal">竞</span>
      </div>
    </aside>

    <main class="form-panel">
      <div class="mobile-brand">
        <div class="brand-mark">竞</div>
        <div>
          <strong>竞赛项目管理平台</strong>
          <span>高校教师赛事与项目档案库</span>
        </div>
      </div>

      <div class="login-card">
        <div class="login-card-head">
          <p class="eyebrow">Sign in</p>
          <h2>欢迎回来</h2>
          <p class="login-desc">请登录以继续管理您的赛事与项目档案</p>
        </div>

        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          size="large"
          @keyup.enter="onSubmit"
        >
          <el-form-item label="账号" prop="username">
            <el-input
              v-model="form.username"
              placeholder="请输入用户名"
              :prefix-icon="User"
              clearable
            />
          </el-form-item>
          <el-form-item label="密码" prop="password">
            <el-input
              v-model="form.password"
              type="password"
              placeholder="请输入密码"
              :prefix-icon="Lock"
              show-password
            />
          </el-form-item>
          <el-form-item class="submit-item">
            <el-button type="primary" :loading="loading" class="submit-btn" @click="onSubmit">
              登 录
            </el-button>
          </el-form-item>
        </el-form>
      </div>

      <p class="login-foot">© {{ year }} 竞赛项目管理平台 · 仅限校内教学与科研使用</p>
    </main>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { User, Lock, Sunny, Moon } from '@element-plus/icons-vue'
import { useUserStore } from '@/store/user'
import { useThemeStore } from '@/store/theme'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()
const themeStore = useThemeStore()

const formRef = ref()
const loading = ref(false)
const year = new Date().getFullYear()

const form = reactive({
  username: '',
  password: ''
})

const rules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ required: true, message: '请输入密码', trigger: 'blur' }]
}

const onSubmit = async () => {
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    loading.value = true
    try {
      await userStore.login(form.username, form.password)
      ElMessage.success('登录成功')
      const redirect = route.query.redirect || '/dashboard'
      router.push(redirect)
    } catch (e) {
      // error handled by interceptor
    } finally {
      loading.value = false
    }
  })
}
</script>

<style scoped>
.login-page {
  position: relative;
  display: flex;
  min-height: 100vh;
  background: var(--paper);
}

.theme-toggle {
  position: absolute;
  top: 22px;
  right: 26px;
  z-index: 6;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: color-mix(in srgb, var(--card) 88%, transparent);
  color: var(--ink-soft);
  font-size: 18px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.theme-toggle:hover {
  color: var(--seal);
  border-color: var(--seal);
}

/* ---------- 左侧品牌面板 ---------- */
.brand-panel {
  position: relative;
  flex: 0 1 47%;
  max-width: 640px;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 60px 58px 34px;
  color: #f3f0e7;
  background: #16283d;
  background-image: linear-gradient(158deg, #203955 0%, #14263a 55%, #0d1826 100%);
}

.brand-panel::after {
  content: "";
  position: absolute;
  inset: 0;
  background-image: linear-gradient(rgba(255, 255, 255, 0.045) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.045) 1px, transparent 1px);
  background-size: 34px 34px;
  pointer-events: none;
}

.brand-watermark {
  position: absolute;
  right: -46px;
  bottom: -78px;
  font-family: var(--font-serif);
  font-size: 330px;
  line-height: 1;
  color: rgba(255, 255, 255, 0.035);
  pointer-events: none;
  user-select: none;
}

.brand-content {
  position: relative;
  z-index: 1;
  max-width: 400px;
}

.brand-mark {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 52px;
  height: 52px;
  margin-bottom: 26px;
  font-family: var(--font-serif);
  font-size: 25px;
  font-weight: 700;
  color: #f3f0e7;
  background: var(--seal);
  border-radius: 12px;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.18);
}

.brand-eyebrow {
  margin-bottom: 10px;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.28em;
  text-transform: uppercase;
  color: rgba(201, 164, 92, 0.85);
}

.brand-title {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 34px;
  font-weight: 700;
  letter-spacing: 0.03em;
  color: #f6f3ea;
}

.brand-sub {
  margin: 12px 0 0;
  font-size: 13.5px;
  letter-spacing: 0.02em;
  color: rgba(243, 240, 231, 0.62);
}

.brand-rule {
  width: 56px;
  height: 3px;
  margin: 26px 0;
  border-radius: 2px;
  background: var(--seal);
}

.brand-points {
  list-style: none;
  margin: 0;
  padding: 0;
}

.brand-points li {
  display: flex;
  gap: 12px;
  margin-bottom: 14px;
  font-size: 13px;
  line-height: 1.6;
  color: rgba(243, 240, 231, 0.76);
}

.point-index {
  flex-shrink: 0;
  padding-top: 1px;
  font-family: var(--font-serif);
  font-size: 11px;
  letter-spacing: 0.04em;
  color: rgba(201, 164, 92, 0.85);
}

.brand-foot {
  position: relative;
  z-index: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-top: 20px;
  border-top: 1px solid rgba(255, 255, 255, 0.1);
  font-size: 10.5px;
  letter-spacing: 0.2em;
  text-transform: uppercase;
  color: rgba(243, 240, 231, 0.34);
}

.brand-foot__seal {
  font-family: var(--font-serif);
  font-size: 13px;
  letter-spacing: 0;
  color: rgba(243, 240, 231, 0.5);
}

/* ---------- 右侧表单面板 ---------- */
.form-panel {
  position: relative;
  flex: 1 1 53%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 56px 40px 26px;
}

.login-card {
  width: 100%;
  max-width: 372px;
}

.login-card-head {
  margin-bottom: 28px;
}

.login-card-head .eyebrow {
  margin-bottom: 10px;
}

.login-card-head h2 {
  margin: 0;
  font-family: var(--font-serif);
  font-size: 28px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: var(--ink);
}

.login-desc {
  margin: 8px 0 0;
  font-size: 13px;
  color: var(--ink-muted);
}

.submit-item {
  margin-bottom: 0;
  margin-top: 6px;
}

.submit-btn {
  width: 100%;
  height: 46px;
  font-size: 15px;
  letter-spacing: 0.1em;
}

.login-foot {
  position: absolute;
  bottom: 22px;
  left: 0;
  right: 0;
  text-align: center;
  font-size: 11px;
  letter-spacing: 0.04em;
  color: var(--ink-muted);
}

.mobile-brand {
  display: none;
}

@media (max-width: 900px) {
  .brand-panel {
    display: none;
  }
  .form-panel {
    flex: 1 1 100%;
    justify-content: center;
    padding: 72px 24px 48px;
  }
  .mobile-brand {
    display: flex;
    align-items: center;
    gap: 12px;
    width: 100%;
    max-width: 372px;
    margin-bottom: 26px;
  }
  .mobile-brand .brand-mark {
    width: 42px;
    height: 42px;
    margin: 0;
    font-size: 20px;
    border-radius: 10px;
  }
  .mobile-brand strong {
    display: block;
    font-family: var(--font-serif);
    font-size: 15px;
    color: var(--ink);
  }
  .mobile-brand span {
    font-size: 11px;
    letter-spacing: 0.06em;
    color: var(--ink-muted);
  }
  .login-foot {
    position: static;
    margin-top: 36px;
  }
}
</style>
