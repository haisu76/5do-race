<template>
  <div class="app-shell">
    <!-- 移动端抽屉遮罩 -->
    <transition name="overlay">
      <div v-if="isMobile && mobileOpen" class="nav-overlay" @click="mobileOpen = false" />
    </transition>

    <aside
      class="sidebar"
      :class="{
        'is-collapsed': collapsed && !isMobile,
        'is-mobile': isMobile,
        'is-open': mobileOpen
      }"
    >
      <div class="brand" @click="goHome">
        <div class="brand-mark">竞</div>
        <div v-show="!collapsed || isMobile" class="brand-text">
          <span class="brand-name">竞赛项目管理平台</span>
          <span class="brand-sub">Competition Archive</span>
        </div>
      </div>

      <el-menu
        :default-active="activeMenu"
        :collapse="collapsed && !isMobile"
        :collapse-transition="false"
        router
        class="sidebar-menu"
        @select="onMenuSelect"
      >
        <el-menu-item-group title="总览">
          <el-menu-item index="/dashboard">
            <el-icon><Odometer /></el-icon>
            <template #title>仪表盘</template>
          </el-menu-item>
        </el-menu-item-group>

        <el-menu-item-group title="赛事管理">
          <el-menu-item index="/competitions">
            <el-icon><Trophy /></el-icon>
            <template #title>教师赛事</template>
          </el-menu-item>
          <el-menu-item index="/official-competitions">
            <el-icon><Medal /></el-icon>
            <template #title>正式赛事</template>
          </el-menu-item>
          <el-menu-item index="/student-competitions">
            <el-icon><User /></el-icon>
            <template #title>学生赛事</template>
          </el-menu-item>
          <el-menu-item index="/recommended">
            <el-icon><Promotion /></el-icon>
            <template #title>优选赛事</template>
          </el-menu-item>
          <el-menu-item index="/awards">
            <el-icon><TrophyBase /></el-icon>
            <template #title>获奖情况</template>
          </el-menu-item>
          <el-menu-item index="/competition-library">
            <el-icon><Files /></el-icon>
            <template #title>备选赛事</template>
          </el-menu-item>
        </el-menu-item-group>

        <el-menu-item-group title="团队管理">
          <el-menu-item index="/students">
            <el-icon><UserFilled /></el-icon>
            <template #title>学生档案</template>
          </el-menu-item>
          <el-menu-item index="/teachers">
            <el-icon><School /></el-icon>
            <template #title>教师档案</template>
          </el-menu-item>
        </el-menu-item-group>

        <el-menu-item-group title="项目资产">
          <el-menu-item index="/projects">
            <el-icon><Folder /></el-icon>
            <template #title>建设项目</template>
          </el-menu-item>
          <el-menu-item index="/reference">
            <el-icon><Collection /></el-icon>
            <template #title>参考项目</template>
          </el-menu-item>
        </el-menu-item-group>

        <el-menu-item-group v-if="userStore.isAdmin" title="系统管理">
          <el-menu-item index="/auto-search">
            <el-icon><Aim /></el-icon>
            <template #title>发现比赛</template>
          </el-menu-item>
          <el-menu-item index="/users">
            <el-icon><Avatar /></el-icon>
            <template #title>用户管理</template>
          </el-menu-item>
          <el-menu-item index="/settings">
            <el-icon><Tools /></el-icon>
            <template #title>系统设置</template>
          </el-menu-item>
          <el-menu-item index="/operation-logs">
            <el-icon><Document /></el-icon>
            <template #title>操作日志</template>
          </el-menu-item>
        </el-menu-item-group>
      </el-menu>

      <div v-if="!collapsed || isMobile" class="sidebar-foot">
        <span class="sidebar-foot__dot" />
        <span>5Do@赛事管理v1.0</span>
      </div>
    </aside>

    <div class="app-body">
      <header class="topbar">
        <div class="topbar__left">
          <button
            class="icon-btn"
            type="button"
            :aria-label="isMobile ? '打开导航' : collapsed ? '展开侧边栏' : '收起侧边栏'"
            @click="toggleNav"
          >
            <el-icon>
              <Menu v-if="isMobile" />
              <Expand v-else-if="collapsed" />
              <Fold v-else />
            </el-icon>
          </button>
          <div class="topbar__crumb">
            <el-breadcrumb separator="/">
              <el-breadcrumb-item :to="{ path: '/dashboard' }">首页</el-breadcrumb-item>
              <el-breadcrumb-item>{{ currentTitle }}</el-breadcrumb-item>
            </el-breadcrumb>
          </div>
        </div>

        <div class="topbar__right">
          <span class="topbar__date">{{ today }}</span>
          <el-tooltip :content="themeStore.isDark ? '切换到浅色' : '切换到深色'" placement="bottom">
            <button class="icon-btn" type="button" @click="themeStore.toggle()">
              <el-icon><Sunny v-if="themeStore.isDark" /><Moon v-else /></el-icon>
            </button>
          </el-tooltip>
          <span class="topbar__divider" />
          <el-dropdown trigger="click" @command="handleCommand">
            <span class="user-info">
              <el-avatar :size="32" class="user-avatar">
                {{ (userStore.user?.name || 'U').charAt(0) }}
              </el-avatar>
              <span class="user-info__text">
                <span class="username">{{ userStore.user?.name }}</span>
                <span class="user-role">{{ userStore.isAdmin ? '管理员' : '教师' }}</span>
              </span>
              <el-icon class="user-info__caret"><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="profile">
                  <el-icon><User /></el-icon>个人中心
                </el-dropdown-item>
                <el-dropdown-item command="logout" divided>
                  <el-icon><SwitchButton /></el-icon>退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <main class="main-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessageBox, ElMessage } from 'element-plus'
import { Fold, Expand, Menu, Moon, Sunny, ArrowDown, Aim, Document } from '@element-plus/icons-vue'
import { useUserStore } from '@/store/user'
import { useThemeStore } from '@/store/theme'

const router = useRouter()
const route = useRoute()
const userStore = useUserStore()
const themeStore = useThemeStore()

const collapsed = ref(false)
const isMobile = ref(false)
const mobileOpen = ref(false)
let mediaQuery = null

const syncViewport = (e) => {
  isMobile.value = e.matches
  if (!e.matches) mobileOpen.value = false
}

onMounted(() => {
  mediaQuery = window.matchMedia('(max-width: 960px)')
  syncViewport(mediaQuery)
  mediaQuery.addEventListener('change', syncViewport)
})

onBeforeUnmount(() => {
  mediaQuery?.removeEventListener('change', syncViewport)
})

watch(
  () => route.fullPath,
  () => {
    mobileOpen.value = false
  }
)

const toggleNav = () => {
  if (isMobile.value) {
    mobileOpen.value = !mobileOpen.value
  } else {
    collapsed.value = !collapsed.value
  }
}

const activeMenu = computed(() => {
  const path = route.path
  if (path.startsWith('/projects/')) return '/projects'
  return path
})

const currentTitle = computed(() => route.meta?.title || '')

const today = computed(() => {
  const d = new Date()
  return `${d.getFullYear()}.${String(d.getMonth() + 1).padStart(2, '0')}.${String(
    d.getDate()
  ).padStart(2, '0')}`
})

const goHome = () => {
  router.push('/dashboard')
  if (isMobile.value) mobileOpen.value = false
}

const onMenuSelect = () => {
  if (isMobile.value) mobileOpen.value = false
}

const handleCommand = async (cmd) => {
  if (cmd === 'profile') {
    router.push('/profile')
  } else if (cmd === 'logout') {
    try {
      await ElMessageBox.confirm('确认退出登录？', '提示', { type: 'warning' })
      userStore.logout()
      ElMessage.success('已退出')
      router.push('/login')
    } catch (e) {}
  }
}
</script>

<style scoped>
.app-shell {
  display: flex;
  height: 100vh;
  overflow: hidden;
}

/* ---------- 侧边栏 ---------- */
.sidebar {
  position: relative;
  z-index: 30;
  display: flex;
  flex-direction: column;
  width: 238px;
  flex-shrink: 0;
  background: #16283d;
  background-image: linear-gradient(178deg, #1b3049 0%, #142437 52%, #0f1b29 100%);
  transition: width 0.26s ease, transform 0.28s ease;
  overflow: hidden;
}

html.dark .sidebar {
  background-image: linear-gradient(178deg, #0e141d 0%, #0a0f16 60%, #070a0f 100%);
}

.sidebar.is-collapsed {
  width: 74px;
}

.sidebar.is-mobile {
  position: fixed;
  inset: 0 auto 0 0;
  width: 260px;
  transform: translateX(-102%);
  box-shadow: 24px 0 60px -30px rgba(0, 0, 0, 0.7);
}

.sidebar.is-mobile.is-open {
  transform: translateX(0);
}

.brand {
  display: flex;
  align-items: center;
  gap: 11px;
  height: 66px;
  padding: 0 18px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  cursor: pointer;
  overflow: hidden;
  white-space: nowrap;
}

.is-collapsed .brand {
  padding: 0 20px;
}

.brand-mark {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 700;
  color: #f5f1e6;
  background: var(--seal);
  border-radius: 9px;
  box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.18);
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.3;
  overflow: hidden;
}

.brand-name {
  font-family: var(--font-serif);
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: #f3f0e7;
}

.brand-sub {
  font-size: 10px;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: rgba(243, 240, 231, 0.42);
}

.sidebar-menu {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  padding: 10px 12px 20px;
  --el-menu-bg-color: transparent;
  --el-menu-text-color: rgba(243, 240, 231, 0.72);
  --el-menu-hover-bg-color: rgba(255, 255, 255, 0.06);
  --el-menu-active-color: #ffffff;
  --el-menu-item-height: 42px;
}

.sidebar-menu::-webkit-scrollbar {
  width: 4px;
  height: 0;
}
.sidebar-menu::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.16);
}

.sidebar-menu :deep(.el-menu-item-group__title) {
  padding: 16px 12px 7px;
  font-family: var(--font-sans);
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.18em;
  color: rgba(243, 240, 231, 0.34);
}

.sidebar-menu :deep(.el-menu-item) {
  position: relative;
  border-radius: 8px;
  margin-bottom: 3px;
  font-size: 13.5px;
  letter-spacing: 0.01em;
}

.sidebar-menu :deep(.el-menu-item .el-icon) {
  font-size: 17px;
}

.sidebar-menu :deep(.el-menu-item:hover) {
  color: #fff;
}

.sidebar-menu :deep(.el-menu-item.is-active) {
  color: #fff;
  font-weight: 600;
  background: rgba(255, 255, 255, 0.1);
}

.sidebar-menu :deep(.el-menu-item.is-active::before) {
  content: "";
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 18px;
  border-radius: 0 2px 2px 0;
  background: var(--seal);
}

.sidebar-menu.el-menu--collapse {
  padding: 10px 8px 20px;
}

.sidebar-menu.el-menu--collapse :deep(.el-menu-item-group__title) {
  display: none;
}

.sidebar-menu.el-menu--collapse :deep(.el-menu-item) {
  justify-content: center;
}

.sidebar-foot {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 14px 20px 16px;
  font-size: 11px;
  letter-spacing: 0.08em;
  color: rgba(243, 240, 231, 0.36);
  border-top: 1px solid rgba(255, 255, 255, 0.07);
  white-space: nowrap;
}

.sidebar-foot__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--brass);
  box-shadow: 0 0 0 3px rgba(156, 122, 52, 0.18);
}

.nav-overlay {
  position: fixed;
  inset: 0;
  z-index: 25;
  background: rgba(12, 18, 28, 0.52);
  backdrop-filter: blur(2px);
}

.overlay-enter-active,
.overlay-leave-active {
  transition: opacity 0.24s ease;
}
.overlay-enter-from,
.overlay-leave-to {
  opacity: 0;
}

/* ---------- 主体 ---------- */
.app-body {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-width: 0;
}

.topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  height: 64px;
  padding: 0 24px;
  background: color-mix(in srgb, var(--card) 88%, transparent);
  backdrop-filter: blur(10px);
  border-bottom: 1px solid var(--line);
  flex-shrink: 0;
}

.topbar__left,
.topbar__right {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.topbar__crumb {
  min-width: 0;
}

.topbar__date {
  font-size: 12px;
  letter-spacing: 0.08em;
  color: var(--ink-muted);
  font-variant-numeric: tabular-nums;
}

.topbar__divider {
  width: 1px;
  height: 22px;
  background: var(--line);
}

.icon-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  padding: 0;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: transparent;
  color: var(--ink-soft);
  font-size: 17px;
  cursor: pointer;
  transition: all 0.18s ease;
}

.icon-btn:hover {
  color: var(--seal);
  border-color: var(--seal);
  background: var(--el-fill-color-light);
}

.user-info {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 4px 8px 4px 4px;
  border-radius: 999px;
  cursor: pointer;
  transition: background 0.18s ease;
}

.user-info:hover {
  background: var(--el-fill-color-light);
}

.user-avatar {
  background: var(--indigo);
  color: #fff;
  font-family: var(--font-serif);
  font-size: 14px;
  flex-shrink: 0;
}

html.dark .user-avatar {
  color: #10161f;
}

.user-info__text {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}

.username {
  font-size: 13px;
  font-weight: 500;
  color: var(--ink);
}

.user-role {
  font-size: 10.5px;
  letter-spacing: 0.06em;
  color: var(--ink-muted);
}

.user-info__caret {
  font-size: 12px;
  color: var(--ink-muted);
}

.main-content {
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  background: transparent;
}

@media (max-width: 960px) {
  .topbar {
    height: 58px;
    padding: 0 14px;
  }
  .topbar__crumb,
  .topbar__date {
    display: none;
  }
  .user-info__text,
  .user-info__caret {
    display: none;
  }
  .topbar__divider {
    display: none;
  }
}
</style>
