import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '@/store/user'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { public: true }
  },
  {
    path: '/',
    component: () => import('@/layouts/MainLayout.vue'),
    redirect: '/dashboard',
    children: [
      { path: 'dashboard', name: 'Dashboard', component: () => import('@/views/Dashboard.vue'), meta: { title: '仪表盘' } },
      { path: 'competitions', name: 'Competitions', component: () => import('@/views/competitions/CompetitionList.vue'), meta: { title: '教师赛事' } },
      { path: 'official-competitions', name: 'OfficialCompetitions', component: () => import('@/views/competitions/OfficialCompetitions.vue'), meta: { title: '正式赛事' } },
      { path: 'competition-library', name: 'CompetitionLibrary', component: () => import('@/views/library/CompetitionLibrary.vue'), meta: { title: '备选赛事' } },
      { path: 'student-competitions', name: 'StudentCompetitions', component: () => import('@/views/competitions/StudentCompetitions.vue'), meta: { title: '学生赛事' } },
      { path: 'awards', name: 'Awards', component: () => import('@/views/awards/AwardStatistics.vue'), meta: { title: '获奖情况' } },
      { path: 'my-competitions', name: 'MyCompetitions', component: () => import('@/views/my/MyCompetitions.vue'), meta: { title: '我的参赛' } },
      { path: 'students', name: 'Students', component: () => import('@/views/students/StudentArchive.vue'), meta: { title: '学生档案' } },
      { path: 'teachers', name: 'Teachers', component: () => import('@/views/teachers/TeacherArchive.vue'), meta: { title: '教师档案' } },
      { path: 'projects', name: 'Projects', component: () => import('@/views/projects/ProjectList.vue'), meta: { title: '建设项目' } },
      { path: 'projects/:id', name: 'ProjectDetail', component: () => import('@/views/projects/ProjectDetail.vue'), meta: { title: '项目详情' } },
      { path: 'reference', name: 'Reference', component: () => import('@/views/reference/ReferenceList.vue'), meta: { title: '参考项目' } },
      { path: 'recommended', name: 'Recommended', component: () => import('@/views/recommended/RecommendedCompetitions.vue'), meta: { title: '优选赛事' } },
      { path: 'auto-search', name: 'AutoSearch', component: () => import('@/views/auto-search/AutoSearch.vue'), meta: { title: '发现比赛', admin: true } },
      { path: 'settings', name: 'Settings', component: () => import('@/views/settings/SystemSettings.vue'), meta: { title: '系统设置', admin: true } },
      { path: 'operation-logs', name: 'OperationLogs', component: () => import('@/views/logs/OperationLog.vue'), meta: { title: '操作日志', admin: true } },
      { path: 'users', name: 'Users', component: () => import('@/views/users/UserList.vue'), meta: { title: '用户管理', admin: true } },
      { path: 'profile', name: 'Profile', component: () => import('@/views/profile/Profile.vue'), meta: { title: '个人中心' } }
    ]
  },
  { path: '/:pathMatch(.*)*', redirect: '/dashboard' }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, from, next) => {
  const userStore = useUserStore()
  if (to.meta.public) {
    if (to.path === '/login' && userStore.isLoggedIn) {
      return next('/dashboard')
    }
    return next()
  }
  if (!userStore.isLoggedIn) {
    return next({ path: '/login', query: { redirect: to.fullPath } })
  }
  if (to.meta.admin && !userStore.isAdmin) {
    return next('/dashboard')
  }
  next()
})

export default router
