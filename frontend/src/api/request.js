import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { useUserStore } from '@/store/user'

// 访问白名单拦截提示：用整页提示替代空白的页面
let ipBlockedShown = false

const showIpBlocked = (message, ip) => {
  if (ipBlockedShown || typeof document === 'undefined') return
  ipBlockedShown = true
  const overlay = document.createElement('div')
  overlay.style.cssText = [
    'position:fixed', 'inset:0', 'z-index:99999',
    'display:flex', 'align-items:center', 'justify-content:center', 'padding:24px',
    'background:#f6f4ef', 'color:#1f2733',
    'font-family:-apple-system,"Segoe UI","Microsoft YaHei",sans-serif'
  ].join(';')

  const card = document.createElement('div')
  card.style.cssText =
    'max-width:560px;width:100%;padding:36px 40px;background:#fff;border-radius:16px;box-shadow:0 20px 60px -32px rgba(15,27,41,.5)'

  const mark = document.createElement('div')
  mark.textContent = '!'
  mark.style.cssText =
    'width:44px;height:44px;border-radius:12px;background:#9c3536;color:#fff;display:flex;align-items:center;justify-content:center;font-size:20px;font-weight:700'

  const title = document.createElement('h1')
  title.textContent = '访问被拒绝'
  title.style.cssText = 'margin:18px 0 10px;font-size:20px'

  const desc = document.createElement('p')
  desc.textContent = message || '当前 IP 不在平台访问白名单内，访问已被拒绝。'
  desc.style.cssText = 'margin:0 0 10px;font-size:13.5px;line-height:1.85;color:#4a5568'

  const ipText = document.createElement('p')
  ipText.textContent = `当前来源 IP：${ip || '未知'}`
  ipText.style.cssText = 'margin:0 0 10px;font-size:13px;color:#4a5568'

  const tip = document.createElement('p')
  tip.textContent = '请联系管理员在「系统设置 → 平台访问白名单」中把该 IP 或网段加入白名单后重试。'
  tip.style.cssText = 'margin:0 0 18px;font-size:13px;color:#4a5568'

  const retry = document.createElement('button')
  retry.textContent = '重新加载'
  retry.style.cssText =
    'padding:8px 18px;border:none;border-radius:8px;background:#9c3536;color:#fff;font-size:13px;cursor:pointer'
  retry.onclick = () => window.location.reload()

  card.append(mark, title, desc, ipText, tip, retry)
  overlay.appendChild(card)
  document.body.appendChild(overlay)
}

const request = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api',
  timeout: 30000
})

request.interceptors.request.use(
  (config) => {
    const userStore = useUserStore()
    if (userStore.token) {
      config.headers.Authorization = `Bearer ${userStore.token}`
    }
    return config
  },
  (error) => Promise.reject(error)
)

request.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const status = error.response?.status
    const data = error.response?.data
    // 被访问白名单拦截时给出明确的整页提示，避免前端出现空白页
    if (status === 403 && data?.code === 'IP_NOT_ALLOWED') {
      showIpBlocked(data.detail, data.ip)
      return Promise.reject(error)
    }
    const detail = data?.detail || error.message || '请求失败'
    if (status === 401) {
      // 只有确实带着 token 仍被拒绝时才判定登录过期；
      // 未登录时的并发请求不应清掉刚登录的会话（否则会吞掉操作成功提示）
      const hadToken = Boolean(error.config?.headers?.Authorization)
      const userStore = useUserStore()
      if (hadToken) {
        ElMessage.error('登录已过期，请重新登录')
        userStore.logout()
        if (router.currentRoute.value.path !== '/login') {
          router.push('/login')
        }
      } else if (userStore.token) {
        // 已登录但本次请求没带 token，不登出，仅提示
        ElMessage.error(detail || '请求未携带登录凭证，请刷新页面')
      } else {
        ElMessage.error('请先登录')
      }
    } else if (status === 403) {
      ElMessage.error(detail || '无权操作')
    } else {
      ElMessage.error(detail)
    }
    return Promise.reject(error)
  }
)

export default request
