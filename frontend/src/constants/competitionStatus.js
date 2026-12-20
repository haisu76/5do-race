// 赛事状态统一取值，教师赛事 / 学生赛事 / 我的参赛 / 指导学生 共用
export const COMPETITION_STATUSES = ['未参赛', '待报名', '已报名', '初赛中', '决赛中', '已完结']

export const competitionStatusClass = (status) => {
  if (status === '已完结') return 'pill--success'
  if (status === '初赛中' || status === '决赛中') return 'pill--warning'
  if (status === '已报名') return 'pill--indigo'
  return 'pill--outline'
}
