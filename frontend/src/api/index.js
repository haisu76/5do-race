import request from './request'

export const authApi = {
  login: (data) => request.post('/auth/login-json', data),
  me: () => request.get('/auth/me')
}

export const userApi = {
  list: (params) => request.get('/users', { params }),
  create: (data) => request.post('/users', data),
  update: (id, data) => request.put(`/users/${id}`, data),
  remove: (id) => request.delete(`/users/${id}`),
  changePassword: (data) => request.post('/users/change-password', data)
}

export const competitionApi = {
  list: (params) => request.get('/competitions', { params }),
  create: (data) => request.post('/competitions', data),
  update: (id, data) => request.put(`/competitions/${id}`, data),
  updateAwardSetup: (id, data) => request.put(`/competitions/${id}/award-setup`, data),
  remove: (id) => request.delete(`/competitions/${id}`),
  detail: (id) => request.get(`/competitions/${id}`),
  importCompetitions: (formData) =>
    request.post('/competitions/import', formData, { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 120000 }),
  importTemplate: () => request.get('/competitions/import-template', { responseType: 'blob' })
}

export const teacherCompetitionApi = {
  list: (params) => request.get('/teacher-competitions', { params }),
  create: (data) => request.post('/teacher-competitions', data),
  update: (id, data) => request.put(`/teacher-competitions/${id}`, data),
  remove: (id) => request.delete(`/teacher-competitions/${id}`)
}

export const studentCompetitionApi = {
  list: (params) => request.get('/student-competitions', { params }),
  create: (data) => request.post('/student-competitions', data),
  update: (id, data) => request.put(`/student-competitions/${id}`, data),
  remove: (id) => request.delete(`/student-competitions/${id}`),
  detail: (id) => request.get(`/student-competitions/${id}`),
  importCompetitions: (formData) =>
    request.post('/student-competitions/import', formData, { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 120000 }),
  importTemplate: () => request.get('/student-competitions/import-template', { responseType: 'blob' })
}

export const studentApi = {
  list: (params) => request.get('/students', { params }),
  create: (data) => request.post('/students', data),
  update: (id, data) => request.put(`/students/${id}`, data),
  remove: (id) => request.delete(`/students/${id}`),
  detail: (id) => request.get(`/students/${id}`),
  importStudents: (formData) =>
    request.post('/students/import', formData, { headers: { 'Content-Type': 'multipart/form-data' }, timeout: 120000 }),
  importTemplate: () => request.get('/students/import-template', { responseType: 'blob' })
}

export const teacherProfileApi = {
  list: (params) => request.get('/teacher-profiles', { params }),
  departments: () => request.get('/teacher-profiles/departments'),
  create: (data) => request.post('/teacher-profiles', data),
  update: (id, data) => request.put(`/teacher-profiles/${id}`, data),
  remove: (id) => request.delete(`/teacher-profiles/${id}`)
}

export const projectApi = {
  list: (params) => request.get('/projects', { params }),
  detail: (id) => request.get(`/projects/${id}`),
  create: (data) => request.post('/projects', data),
  update: (id, data) => request.put(`/projects/${id}`, data),
  remove: (id) => request.delete(`/projects/${id}`),
  linkCompetition: (id, data) => request.post(`/projects/${id}/competitions`, data),
  unlinkCompetition: (id, linkId) => request.delete(`/projects/${id}/competitions/${linkId}`)
}

export const referenceProjectApi = {
  list: (params) => request.get('/reference-projects', { params }),
  create: (data) => request.post('/reference-projects', data),
  batchImport: (items) => request.post('/reference-projects/import', { items }),
  update: (id, data) => request.put(`/reference-projects/${id}`, data),
  remove: (id) => request.delete(`/reference-projects/${id}`),
  toggleFavorite: (id, isFavorite) => request.post(`/reference-projects/${id}/favorite`, { is_favorite: isFavorite }),
  setAttention: (id, level) => request.post(`/reference-projects/${id}/attention`, { attention_level: level }),
  promote: (id, data) => request.post(`/reference-projects/${id}/promote`, data || {})
}

export const statsApi = {
  dashboard: (params) => request.get('/stats/dashboard', { params }),
  awards: (params) => request.get('/stats/awards', { params })
}

export const recommendedApi = {
  list: (params) => request.get('/recommended-competitions', { params }),
  search: (data) => request.post('/recommended-competitions/search', data),
  promote: (id) => request.post(`/recommended-competitions/${id}/promote`),
  update: (id, data) => request.put(`/recommended-competitions/${id}`, data),
  remove: (id) => request.delete(`/recommended-competitions/${id}`)
}

export const competitionLibraryApi = {
  meta: () => request.get('/competition-library/meta'),
  list: (params) => request.get('/competition-library', { params }),
  detail: (id) => request.get(`/competition-library/${id}`),
  challengeTopics: (params) => request.get('/competition-library/challenge-topics', { params }),
  challengeTopicFields: () => request.get('/competition-library/challenge-topics/fields'),
  transfer: (ids) => request.post('/competition-library/transfer', { ids }),
  transferOfficial: (ids) => request.post('/competition-library/transfer-official', { ids })
}

export const autoSearchApi = {
  config: () => request.get('/auto-search/config'),
  updateConfig: (data) => request.put('/auto-search/config', data),
  status: () => request.get('/auto-search/status'),
  run: (data) => request.post('/auto-search/run', data),
  runs: (params) => request.get('/auto-search/runs', { params })
}

export const settingsApi = {
  get: () => request.get('/settings'),
  update: (data) => request.put('/settings', data)
}

export const aiImportApi = {
  status: () => request.get('/ai-import/status'),
  preview: (formData) =>
    request.post('/ai-import/preview', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 180000
    }),
  confirm: (data) => request.post('/ai-import/confirm', data),
  getConfig: () => request.get('/ai-import/config'),
  updateConfig: (data) => request.put('/ai-import/config', data)
}

export const ipWhitelistApi = {
  get: () => request.get('/ip-whitelist'),
  update: (data) => request.put('/ip-whitelist', data),
  currentIp: () => request.get('/ip-whitelist/current-ip')
}

export const backupApi = {
  list: (params) => request.get('/backups', { params }),
  getConfig: () => request.get('/backups/config'),
  updateConfig: (data) => request.put('/backups/config', data),
  run: () => request.post('/backups/run', {}, { timeout: 600000 }),
  download: (id) => request.get(`/backups/${id}/download`, { responseType: 'blob', timeout: 600000 })
}

export const operationLogApi = {
  list: (params) => request.get('/operation-logs', { params }),
  modules: () => request.get('/operation-logs/modules'),
  operators: () => request.get('/operation-logs/operators')
}