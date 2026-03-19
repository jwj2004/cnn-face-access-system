import { createRouter, createWebHistory } from "vue-router";
import { useUserStore } from "../store/user";
// 1. 必须导入独立的待机页组件
import Standby from "../views/Standby.vue";
import Login from "../views/Login.vue";
import Register from "../views/Register.vue";
import FaceCollect from "../views/FaceCollect.vue";
import FaceRecognize from "../views/FaceRecognize.vue";
import AdminRecords from "../views/AdminRecords.vue";
import ChatBot from "../views/ChatBot.vue";

// 清空登录存储（保留原有逻辑，无需修改）
const clearLoginStorage = () => {
  localStorage.removeItem("token");
  localStorage.removeItem("refresh_token");
  localStorage.removeItem("token_expire");
  localStorage.removeItem("access_token"); // 兼容旧键
};

// 2. 核心修改：路由列表（适配待机页）
const routes = [
  // ✅ 关键修改1：默认路由指向待机页
  { path: "/", component: Standby, meta: { requiresAuth: false } },
  // 登录/注册路由（保留）
  { path: "/login", component: Login, meta: { requiresAuth: false } },
  { path: "/register", component: Register, meta: { requiresAuth: false } },
  // 功能路由（需授权，保留）
  {
    path: "/face/collect",
    name: "FaceCollect",
    component: FaceCollect,
    meta: { requiresAuth: true }
  },
  {
    path: "/face/recognize",
    name: "FaceRecognize",
    component: FaceRecognize,
    meta: { requiresAuth: true }
  },
  {
    path: "/admin/records", // ✅ 管理员页面实际路径
    name: "AdminRecords",
    component: AdminRecords,
    meta: { requiresAuth: true, isAdmin: true } // ✅ 标记管理员页面
  },
  {
    path: "/chat",
    name: "ChatBot",
    component: ChatBot,
    meta: { requiresAuth: true }
  },
  // 兼容旧路由（保留）
  { path: "/face-collect", redirect: "/face/collect" },
  { path: "/face-recognize", redirect: "/face/recognize" },
  // ✅ 关键修改2：404路由跳待机页（而非登录页）
  { path: "/:pathMatch(.*)*", redirect: "/" }
];

// 创建路由实例（保留）
const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes
});

// Token过期校验（优化空值保护，无需修改）
const isTokenExpired = () => {
  const userStore = useUserStore();
  if (!userStore.token) return true; // 无Token直接视为过期
  const expireTime = localStorage.getItem("token_expire");
  if (!expireTime) return false; // 无过期时间则不校验
  return Date.now() > Number(expireTime);
};

// 3. 核心修改：路由守卫逻辑（彻底修复跳转后返回问题）
router.beforeEach(async (to, from, next) => {
  const userStore = useUserStore();
  const hasValidToken = !!userStore.token?.trim(); // 可选链避免空值报错
  const tokenExpired = hasValidToken && isTokenExpired();

  console.log(`[路由守卫] 目标页面: ${to.path} | 存在Token: ${hasValidToken} | Token过期: ${tokenExpired}`);

  // ✅ Token过期跳待机页
  if (tokenExpired) {
    clearLoginStorage();
    userStore.logout();
    next("/");
    return;
  }

  // ✅ 需授权但无Token → 跳待机页
  if (to.meta.requiresAuth && !hasValidToken) {
    next("/");
  }
  // ✅ 核心修复：管理员页面直接放行（即使从登录页跳转）
  else if (to.meta.isAdmin && hasValidToken) {
    next(); // 管理员页面无条件放行，不做任何拦截
  }
  // ✅ 已登录访问登录页 → 直接跳管理员/采集页（避免停留在登录页）
  else if (hasValidToken && to.path === "/login") {
    // 从登录接口响应中临时存储is_staff（内存）
    const isStaff = sessionStorage.getItem("is_staff") === "true";
    next(isStaff ? "/admin/records" : "/face/collect");
  }
  // ✅ 已登录访问待机/注册页 → 不强制跳转
  else if (hasValidToken && (to.path === "/" || to.path === "/register")) {
    next();
  }
  // 其他情况正常放行
  else {
    next();
  }
});

// 4. 核心修改：路由错误处理跳待机页
router.onError((err) => {
  console.error("[路由错误]", err);
  if (err.message.includes("navigation guard") || err.message.includes("auth")) {
    clearLoginStorage();
    const userStore = useUserStore();
    userStore.logout();
  }
  router.push("/"); // 跳待机页（原逻辑是跳/login）
});

export default router;