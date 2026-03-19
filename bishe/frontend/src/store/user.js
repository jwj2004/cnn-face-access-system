import { defineStore } from 'pinia'

export const useUserStore = defineStore('user', {
  state: () => ({
    // 核心修改：仅初始化内存中的token，不读取localStorage
    token: '',
    userInfo: null,
    // 新增：可选存储refresh_token（仅内存）
    refreshToken: '',
    // 新增：存储管理员标识（仅内存）
    isStaff: false
  }),
  actions: {
    setToken(token) {
      // Token去空格，避免存储无效字符（保留校验逻辑）
      const cleanToken = token?.trim() || ''
      this.token = cleanToken
      // 移除：不再存储到localStorage
      // localStorage.setItem('token', cleanToken)
    },
    // 新增：设置refresh_token（仅内存）
    setRefreshToken(refreshToken) {
      const cleanRefreshToken = refreshToken?.trim() || ''
      this.refreshToken = cleanRefreshToken
    },
    // 新增：设置管理员标识（仅内存）
    setIsStaff(isStaff) {
      this.isStaff = !!isStaff;
      // 临时存储到sessionStorage，供路由守卫使用
      sessionStorage.setItem('is_staff', this.isStaff);
    },
    logout() {
      // 清空内存中的所有登录状态
      this.token = ''
      this.userInfo = null
      this.refreshToken = ''
      this.isStaff = false;
      // 清空sessionStorage
      sessionStorage.removeItem('is_staff');
      // 移除：不再清空localStorage（因为本就没存储）
      // localStorage.removeItem('token')
      // localStorage.removeItem('refresh_token')
      // localStorage.removeItem('token_expire')

      // 修复：使用路由跳转而非window.location，避免刷新
      import('../router').then(({ default: router }) => {
        router.push('/');
      });
    }
  },
  // 确保关闭持久化（即使安装了插件也不会持久化）
  persist: false
})