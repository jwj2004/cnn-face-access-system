import axios from "axios";
import { useUserStore } from "../store/user"; // 新增：引入Pinia的userStore

// 开发时通过 Vite 代理把 /api 转到后端 http://localhost:8000
const instance = axios.create({
  baseURL: "/", // 保持原有基础路径（匹配Vite代理）
  timeout: 15000,
  headers: { "Content-Type": "application/json" }
});

// 请求拦截器：确保Token正确携带，登录/注册接口跳过Token
instance.interceptors.request.use(
  (config) => {
    // ✅ 核心修复1：登录/注册接口不携带Token
    const noAuthPaths = ["/api/auth/login/", "/api/auth/register/"];
    if (noAuthPaths.some(path => config.url.includes(path))) {
      console.log(`⚠️ 跳过Token：${config.url} 为免授权接口`);
      return config;
    }

    // ✅ 核心修复2：从Pinia获取Token（而非localStorage），适配原有逻辑
    const userStore = useUserStore();
    let token = userStore.token || localStorage.getItem("access_token"); // 兼容两种存储方式
    if (token) {
      token = token.trim(); // 去除首尾空格
      config.headers.Authorization = `Bearer ${token}`;
      console.log("✅ 请求携带Token:", token.substring(0, 20) + "...");
    } else {
      console.warn("⚠️ 未检测到access_token，请先登录");
    }
    return config; // 必须返回config，否则请求中断
  },
  (error) => {
    console.error("❌ 请求拦截器错误:", error);
    return Promise.reject(error);
  }
);

// 响应拦截器：统一解析数据，简化前端处理
instance.interceptors.response.use(
  (response) => {
    console.log("✅ 接口响应成功:", response.config.url, "→", response.data);
    return response.data; // 直接返回响应体
  },
  (error) => {
    // 统一错误提示，补充Token过期特殊处理
    error.message = getApiErrorMessage(error);

    // ✅ 核心修复3：登录接口的401不清除Token（避免误判），清除时同步Pinia
    if (error.response?.status === 401 && !error.config.url.includes("/api/auth/login/")) {
      // 清空localStorage
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");
      localStorage.removeItem("token_expire");
      // 清空Pinia中的Token（关键！）
      const userStore = useUserStore();
      userStore.token = "";
      userStore.refreshToken = "";
      userStore.isStaff = false;
      console.warn("⚠️ Token过期/无效，已清空本地存储和Pinia");
    }

    console.error("❌ 接口响应错误:", error.config?.url || "未知接口", "→", error.message);
    return Promise.reject(error);
  }
);

/**
 * 从 DRF 返回的 4xx/5xx 响应里取出可读错误信息
 * @param {Error} err - axios请求错误对象
 * @returns {string} 可读的错误提示
 */
export function getApiErrorMessage(err) {
  // 网络错误/请求超时
  if (!err.response) {
    if (err.code === "ECONNABORTED") {
      return "请求超时，请检查后端服务是否启动（python manage.py runserver 0.0.0.0:8000）";
    }
    return err.message || "网络错误，请检查网络连接";
  }

  const { status, data } = err.response;
  // 401：区分登录接口和其他接口的401
  if (status === 401) {
    if (err.config.url.includes("/api/auth/login/")) {
      return "用户名或密码错误"; // 登录接口401：账号密码错
    } else {
      return "登录状态已过期，请重新登录"; // 其他接口401：Token过期
    }
  }
  // 403：权限不足
  if (status === 403) {
    return "无权限访问该接口（需管理员账号）";
  }
  // 404：接口不存在
  if (status === 404) {
    return "请求的接口不存在，请检查后端路由配置";
  }
  // 500：服务器错误
  if (status === 500) {
    return "服务器内部错误，请稍后重试";
  }

  // 解析DRF返回的错误信息
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail) && data.detail.length) return data.detail[0];

  // 表单验证错误（如注册时用户名重复）
  const firstKey = Object.keys(data)[0];
  if (!firstKey) return "请求失败，请稍后重试";
  const firstVal = data[firstKey];
  if (Array.isArray(firstVal) && firstVal.length) return `${firstKey}：${firstVal[0]}`;
  if (typeof firstVal === "string") return `${firstKey}：${firstVal}`;

  return "请求失败，请稍后重试";
}

// ========== 基础业务接口 ==========
/**
 * 登录接口
 * @param {Object} data - 登录参数 {username, password}
 * @returns {Promise<Object>} 包含token的响应数据
 */
export function login(data) {
  console.log("📤 发起登录请求:", data);
  // 核心修改：将 /api/auth/token/ 改为 /api/auth/login/
  return instance.post("/api/auth/login/", data);
}

/**
 * 注册接口
 * @param {Object} data - 注册参数 {username, password, email?}
 * @returns {Promise<Object>} 注册结果
 */
export function register(data) {
  console.log("📤 发起注册请求:", data);
  return instance.post("/api/auth/register/", data);
}

/**
 * 上传人脸样本（FormData格式）
 * @param {FormData} formData - 包含人脸图片的表单数据
 * @returns {Promise<Object>} 上传结果
 */
export function uploadFaceSample(formData) {
  console.log("📤 发起上传人脸样本请求");
  return instance.post("/api/face/collect/", formData, {
    headers: { "Content-Type": "multipart/form-data" }
  });
}

/**
 * 获取当前用户的人脸样本列表
 * @returns {Promise<Array>} 人脸样本列表
 */
export function listFaceSamples() {
  console.log("📤 发起获取人脸记录请求：/api/face/collect/list/");
  return instance.get("/api/face/collect/list/");
}

/**
 * 人脸识别接口（FormData格式）
 * @param {FormData} formData - 包含待识别图片的表单数据
 * @returns {Promise<Object>} 识别结果
 */
export function recognizeFace(formData) {
  console.log("📤 发起人脸识别请求");
  return instance.post("/api/face/recognize/", formData, {
    headers: { "Content-Type": "multipart/form-data" }
  });
}

/**
 * 管理员获取近期识别记录（兼容原有+新增筛选分页）
 * @param {Object} params - 筛选/分页参数 {days, page, page_size, recognized, username}
 * @returns {Promise<Object>} 包含count和results的分页数据
 */
export function getRecentRecords(params = { days: 7 }) { // ✅ 升级：支持多参数
  console.log(`📤 发起获取近期记录请求`, params);
  // 兼容原有逻辑：如果传的是数字（天数），自动转为params
  const requestParams = typeof params === "number" ? { days: params } : params;
  return instance.get("/api/admin/recognition-records/", {
    params: requestParams // 支持分页/筛选/天数多参数
  });
}

/**
 * 删除指定ID的人脸样本
 * @param {number|string} id - 人脸样本ID
 * @returns {Promise<Object>} 删除结果
 */
export function deleteFaceSample(id) {
  if (!id) {
    return Promise.reject(new Error("删除失败：记录ID不能为空"));
  }
  console.log(`📤 发起删除人脸样本请求，ID：${id}`);
  return instance.delete(`/api/face/collect/${id}/`);
}

// ========== 新增：管理员识别记录操作接口 ==========
/**
 * 删除单条识别记录
 * @param {number|string} id - 识别记录ID
 * @returns {Promise<Object>} 删除结果
 */
export function deleteRecognitionRecord(id) {
  if (!id) {
    return Promise.reject(new Error("删除失败：识别记录ID不能为空"));
  }
  console.log(`📤 发起删除识别记录请求，ID：${id}`);
  return instance.delete(`/api/admin/recognition-records/${id}/`);
}

/**
 * 批量删除识别记录
 * @param {Array<number|string>} ids - 识别记录ID列表
 * @returns {Promise<Object>} 删除结果
 */
export function batchDeleteRecords(ids) {
  if (!Array.isArray(ids) || ids.length === 0) {
    return Promise.reject(new Error("批量删除失败：请选择至少一条记录"));
  }
  console.log(`📤 发起批量删除识别记录请求，IDs：`, ids);
  return instance.post("/api/admin/recognition-records/batch-delete/", { ids });
}

// ========== 智能客服接口 ==========
/**
 * 智能客服对话接口
 * @param {Object} data - 对话参数 {question: 用户问题}
 * @returns {Promise<Object>} 包含answer的响应数据
 */
export function chatBotApi(data) {
  // 入参校验
  if (!data?.question || typeof data.question !== "string" || data.question.trim() === "") {
    return Promise.reject(new Error("智能客服请求失败：问题不能为空"));
  }
  console.log("📤 发起智能客服请求:", data);
  // ✅ 修复接口路径：后端路由是 /api/chatbot/ 而非 /api/chat/bot/
  return instance.post("/api/chatbot/", data);
}

// 导出axios实例（供特殊场景使用）
export default instance;