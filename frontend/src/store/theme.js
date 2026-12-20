import { defineStore } from 'pinia'

const STORAGE_KEY = 'theme'

const applyTheme = (mode) => {
  const root = document.documentElement
  root.classList.toggle('dark', mode === 'dark')
  root.setAttribute('data-theme', mode)
}

export const useThemeStore = defineStore('theme', {
  state: () => ({
    mode: localStorage.getItem(STORAGE_KEY) || 'light'
  }),
  getters: {
    isDark: (state) => state.mode === 'dark'
  },
  actions: {
    setMode(mode) {
      this.mode = mode
      localStorage.setItem(STORAGE_KEY, mode)
      applyTheme(mode)
    },
    toggle() {
      this.setMode(this.mode === 'dark' ? 'light' : 'dark')
    },
    init() {
      applyTheme(this.mode)
    }
  }
})
