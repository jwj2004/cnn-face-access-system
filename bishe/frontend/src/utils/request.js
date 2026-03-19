// src/utils/request.js
import axios from 'axios'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useUserStore } from '@/store/user'
// 注意：不要在这里直接调用 useUserStore()！

const service = axios.create({
  baseURL: import.meta.env.VITE_APP_BASE_API || '/api',
  timeout: 5000
})

// 请求拦截器：在拦截器内部才调用 useUserStore()
service.interceptors.request.use(
  (config) => {
    // ✅ 在拦截器函数内部创建 store 实例
    const userStore = useUserStore()
    if (userStore.token) {
      config.headers.Authorization = `Bearer ${userStore.token}`
    }
    return config
  },
  (error) => {
    console.error('请求拦截器错误：', error)
    return Promise.reject(error)
  }
)

// 响应拦截器：同样在内部调用 useUserStore()
service.interceptors.response.use(
  (response) => response.data,
  (error) => {
    console.error('响应拦截器错误：', error)
    if (error.response?.status === 401) {
      ElMessageBox.confirm(
        '登录状态已过期，请重新登录',
        '提示',
        { confirmButtonText: '重新登录', cancelButtonText: '取消', type: 'warning' }
      ).then(() => {
        // ✅ 在回调内部创建 store 实例
        const userStore = useUserStore()
        userStore.logout()
        window.location.reload()
      })
    } else {
      ElMessage.error(error.response?.data?.message || '请求失败')
    }
    return Promise.reject(error)
  }
)

export default service