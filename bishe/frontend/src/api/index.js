// frontend/src/api/index.js
import request from '../utils/request';

// 已有接口（人脸验证/注册/删除/管理员记录）
export const verifyFace = (data) => request.post('/verify-face/', data);
export const registerFace = (data) => request.post('/register-face/', data);
// ... 其他已有接口

// ✅ 新增：智能客服问答接口
export const chatWithBot = (question) => {
  return request.post('/api/chat/', { question });
};