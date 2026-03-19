<template>
  <!-- 登录容器：点击任意位置切换到登录状态 -->
  <div class="login-container" @click="switchToLogin">
    <!-- 待机页面（初始显示）：仅显示背景图，无任何额外文字/图标 -->
    <div class="standby-view" v-if="!showLogin"></div>

    <!-- 登录表单（点击后显示） -->
    <div class="login-card" v-else>
      <h2>用户登录</h2>
      <form @submit.prevent="handleLogin">
        <div class="form-item">
          <label>用户名</label>
          <input
            ref="usernameInputRef"
            type="text"
            v-model="form.username"
            placeholder="请输入用户名"
            autocomplete="username"
            maxlength="50"
            @input="clearError"
          >
        </div>
        <div class="form-item">
          <label>密码</label>
          <input
            type="password"
            v-model="form.password"
            placeholder="请输入密码"
            autocomplete="current-password"
            maxlength="20"
            @input="clearError"
            @keyup.enter="handleLogin"
          >
        </div>
        <button
          type="submit"
          class="login-btn"
          :disabled="loading"
        >
          {{ loading ? '登录中...' : '登录' }}
        </button>
      </form>
      <div class="error-msg" v-if="errorMsg">{{ errorMsg }}</div>
      <div class="register-link">
        没有账号？<router-link to="/register">去注册</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from "vue";
import { useRouter } from "vue-router";
import { useUserStore } from "../store/user";
import { login, getApiErrorMessage } from "../api/http";

// 控制待机/登录界面切换
const showLogin = ref(false);

// 表单数据
const form = ref({
  username: "",
  password: ""
});

// 状态管理
const loading = ref(false);
const errorMsg = ref("");
const router = useRouter();
const userStore = useUserStore();

// 用户名输入框ref引用
const usernameInputRef = ref(null);

// 切换到登录界面并聚焦输入框
const switchToLogin = () => {
  if (!showLogin.value && !loading.value) {
    showLogin.value = true;
    // 延迟聚焦，确保DOM已更新
    setTimeout(() => focusUsernameInput(), 100);
  }
};

// 聚焦用户名输入框
const focusUsernameInput = () => {
  if (usernameInputRef.value && !loading.value) {
    usernameInputRef.value.focus();
  }
};

// 清空错误提示
const clearError = () => {
  if (errorMsg.value) errorMsg.value = "";
};

// 处理登录逻辑（修复跳转后返回问题）
const handleLogin = async () => {
  try {
    loading.value = true;
    clearError();

    // 基础校验
    const username = form.value.username.trim();
    const password = form.value.password.trim();
    if (!username) {
      errorMsg.value = "请输入用户名";
      return;
    }
    if (!password) {
      errorMsg.value = "请输入密码";
      return;
    }
    if (username.length < 3 || username.length > 50) {
      errorMsg.value = "用户名长度需在3-50个字符之间";
      return;
    }
    if (password.length < 6) {
      errorMsg.value = "密码长度不能少于6个字符";
      return;
    }

    // 调用登录接口
    const res = await login({ username, password });
    console.log("[登录] 接口返回完整数据：", res);

    // 解析数据（兼容后端返回结构）
    const resData = res?.data?.data || res?.data || res;
    const token = resData?.access?.trim();

    if (!token) {
      throw new Error("登录成功，但未获取到有效Token，请检查后端配置");
    }

    // 存储Token到Pinia（内存）
    userStore.setToken(token);
    console.log("[登录] Token已存储：", token.substring(0, 20) + "...");

    // 存储refresh_token（如有）
    if (resData?.refresh) {
      userStore.setRefreshToken(resData.refresh.trim());
    }

    // 核心：管理员跳/admin/records，普通用户跳/face/collect
    const targetPath = resData?.is_staff === true
      ? "/admin/records"
      : "/face/collect";

    console.log("[登录] 跳转目标：", targetPath);

    // 修复：使用replace替换历史记录，避免返回登录页
    router.replace(targetPath);
    form.value = { username: "", password: "" };

  } catch (err) {
    errorMsg.value = getApiErrorMessage(err) || "登录失败，请检查用户名或密码";
    console.error("[登录] 错误详情：", err);
  } finally {
    loading.value = false;
  }
};

// 页面加载后不自动聚焦（保持待机状态）
onMounted(() => {
  // 移除原有自动聚焦逻辑，初始显示待机页
});
</script>

<style scoped>
/* 核心容器样式：背景为login.jpg，仅保留图片内容 */
.login-container {
  display: flex;
  justify-content: center;
  align-items: center;
  width: 100vw;
  height: 100vh;
  margin: 0;
  padding: 0 20px;
  box-sizing: border-box;
  background-image: url('@/assets/images/login.jpg');
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
  background-attachment: fixed;
  position: relative;
  cursor: pointer; /* 待机状态显示手型 */
}

/* 背景遮罩：仅提升图片可读性，不额外添加内容 */
.login-container::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.2); /* 降低遮罩透明度，保留图片原有效果 */
  z-index: 0;
}

/* 待机页面样式：仅占位，无任何内容 */
.standby-view {
  width: 100%;
  height: 100%;
  z-index: 1;
}

/* 登录卡片样式（原有样式保留） */
.login-card {
  width: 100%;
  max-width: 400px;
  padding: 30px;
  background: rgba(255, 255, 255, 0.9);
  border-radius: 8px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.15);
  box-sizing: border-box;
  backdrop-filter: blur(8px);
  z-index: 1;
  animation: fadeIn 0.3s ease;
}

h2 {
  text-align: center;
  color: #333;
  margin-bottom: 20px;
  font-size: 22px;
  font-weight: 600;
}

.form-item {
  margin-bottom: 15px;
}

.form-item label {
  display: block;
  margin-bottom: 5px;
  color: #666;
  font-size: 14px;
  font-weight: 500;
}

.form-item input {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 14px;
  box-sizing: border-box;
  transition: border-color 0.2s;
  background: rgba(255, 255, 255, 0.85);
}

.form-item input:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.1);
}

.login-btn {
  width: 100%;
  padding: 10px;
  background-color: #2563eb;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 16px;
  margin-top: 10px;
  transition: background-color 0.2s;
}

.login-btn:hover:not(:disabled) {
  background-color: #1d4ed8;
}

.login-btn:disabled {
  background-color: #93c5fd;
  cursor: not-allowed;
  opacity: 0.8;
}

.error-msg {
  color: #dc2626;
  font-size: 14px;
  text-align: center;
  margin-top: 10px;
  padding: 8px;
  background-color: rgba(254, 238, 238, 0.9);
  border-radius: 4px;
  animation: fadeIn 0.3s ease;
}

.register-link {
  text-align: center;
  margin-top: 15px;
  font-size: 14px;
  color: #666;
}

.register-link a {
  color: #2563eb;
  text-decoration: none;
}

.register-link a:hover {
  text-decoration: underline;
}

/* 动画效果：删除多余的fadeInUp和pulse动画 */
@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(5px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* 响应式适配：删除待机页文字/图标相关适配 */
@media (max-width: 768px) {
  .login-card {
    max-width: 90%;
  }
}
</style>