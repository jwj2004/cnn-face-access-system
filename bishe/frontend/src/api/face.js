import request from '@/utils/request' // 项目通用请求封装（带token请求头）

// 人脸样本相关接口
export default {
  // 1. 获取当前用户的所有人脸样本列表
  getFaceSampleList() {
    return request({
      url: '/face/collect/list/', // ✅ 移除/api前缀，由request.js的baseURL自动拼接
      method: 'get'
    })
  },
  // 2. 上传人脸样本（新增）
  uploadFaceSample(data) {
    return request({
      url: '/face/collect/', // ✅ 移除/api前缀
      method: 'post',
      data,
      headers: {
        'Content-Type': 'multipart/form-data' // 文件上传必须指定
      }
    })
  },
  // 3. 删除指定人脸样本
  deleteFaceSample(id) {
    return request({
      url: `/face/collect/${id}/`, // ✅ 移除/api前缀
      method: 'delete'
    })
  },
  // 4. 获取单个人脸样本详情（可选，编辑用）
  getFaceSampleDetail(id) {
    return request({
      url: `/face/collect/${id}/`, // ✅ 移除/api前缀
      method: 'get'
    })
  }
}