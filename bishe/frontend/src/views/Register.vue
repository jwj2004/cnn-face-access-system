<template>
  <!-- 直接保留注册内容区，删除侧边栏布局 -->
  <div class="register-container">
    <div class="card">
      <h2>用户注册</h2>
      <form v-if="!success" @submit.prevent="onSubmit" class="register-form">
        <div class="form-group">
          <label for="username">用户名</label>
          <input
            id="username"
            v-model="form.username"
            type="text"
            required
            placeholder="请输入用户名"
            class="form-input"
          />
        </div>
        <div class="form-group">
          <label for="email">邮箱（选填）</label>
          <input
            id="email"
            v-model="form.email"
            type="email"
            placeholder="选填"
            class="form-input"
          />
        </div>
        <div class="form-group">
          <label for="password">密码</label>
          <input
            id="password"
            v-model="form.password"
            type="password"
            required
            placeholder="请输入密码"
            class="form-input"
          />
        </div>
        <button class="btn primary" type="submit" :disabled="loading">
          {{ loading ? "注册中..." : "注册" }}
        </button>
        <p v-if="error" class="msg error">{{ error }}</p>
      </form>
      <div v-else class="success-box">
        <div class="success-icon">✅</div>
        <p class="success-title">注册成功</p>
        <p class="success-desc">用户信息已保存到后端，正在跳转到登录页...</p>
        <p class="redirect-hint">
          {{ countdown }} 秒后自动跳转，或
          <RouterLink to="/login" class="login-link">立即登录</RouterLink>
        </p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref, onUnmounted } from "vue";
import { RouterLink, useRouter } from "vue-router";
import { register, getApiErrorMessage } from "../api/http";

const router = useRouter();
const form = reactive({
  username: "",
  email: "",
  password: ""
});
const loading = ref(false);
const error = ref("");
const success = ref(false);
const countdown = ref(2);
let timer = null;

// 组件卸载时清理定时器，避免内存泄漏
onUnmounted(() => {
  if (timer) {
    clearInterval(timer);
  }
});

async function onSubmit() {
  error.value = "";
  success.value = false;
  loading.value = true;
  try {
    await register({
      username: form.username.trim(),
      password: form.password,
      email: form.email ? form.email.trim() : ""
    });
    success.value = true;
    countdown.value = 2;
    timer = setInterval(() => {
      countdown.value -= 1;
      if (countdown.value <= 0) {
        clearInterval(timer);
        router.push("/login");
      }
    }, 1000);
  } catch (e) {
    error.value = getApiErrorMessage(e);
  } finally {
    loading.value = false;
  }
}
</script>

<style scoped>
/* 注册内容区（保留和登录页同款背景图，删除侧边栏相关样式） */
.register-container {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100vw; /* 占满整个宽度 */
  padding: 20px;
  box-sizing: border-box;
  /* ========== 和登录页统一的背景图 ========== */
  background-image: url('@/assets/images/login-bg.jpg');
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
  background-attachment: fixed;
  position: relative;
  margin: 0; /* 清除默认边距 */
}

/* 背景遮罩（和登录页一致，提升可读性） */
.register-container::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.2);
  z-index: 0;
}

/* 卡片样式（增加毛玻璃效果，和登录页统一） */
.card {
  width: 100%;
  max-width: 400px;
  padding: 32px;
  background: rgba(255, 255, 255, 0.9); /* 半透明白底 */
  border-radius: 12px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
  box-sizing: border-box;
  backdrop-filter: blur(8px); /* 毛玻璃效果，和登录页一致 */
  z-index: 1; /* 高于背景遮罩 */
}

h2 {
  text-align: center;
  color: #1f2937;
  margin: 0 0 24px 0;
  font-size: 24px;
  font-weight: 600;
}

/* 表单样式（保留原有逻辑） */
.register-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-group label {
  font-size: 14px;
  color: #374151;
  font-weight: 500;
}

.form-input {
  padding: 10px 12px;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  font-size: 14px;
  transition: border-color 0.2s, box-shadow 0.2s;
  background: rgba(255, 255, 255, 0.85); /* 输入框半透明，和登录页一致 */
}

.form-input:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.1);
}

/* 按钮样式（保留原有逻辑） */
.btn {
  padding: 10px 16px;
  border-radius: 6px;
  border: none;
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: background-color 0.2s;
}

.btn.primary {
  background-color: #2563eb;
  color: #ffffff;
}

.btn.primary:hover:not(:disabled) {
  background-color: #1d4ed8;
}

.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* 消息提示（保留原有逻辑） */
.msg {
  margin-top: 10px;
  font-size: 14px;
}

.msg.error {
  color: #b91c1c;
}

/* 成功状态（保留原有逻辑） */
.success-box {
  margin-top: 16px;
  padding: 24px;
  background: #ecfdf5;
  border: 1px solid #10b981;
  border-radius: 8px;
  text-align: center;
}

.success-icon {
  font-size: 48px;
  margin-bottom: 12px;
}

.success-title {
  font-size: 1.25rem;
  font-weight: 600;
  color: #059669;
  margin: 0 0 8px 0;
}

.success-desc {
  color: #047857;
  margin: 0 0 12px 0;
  font-size: 14px;
}

.redirect-hint {
  color: #065f46;
  margin: 0;
  font-size: 14px;
}

.login-link {
  color: #2563eb;
  text-decoration: none;
  font-weight: 500;
}

.login-link:hover {
  text-decoration: underline;
}

/* 响应式适配（保留原有逻辑） */
@media (max-width: 480px) {
  .card {
    padding: 24px;
  }
}
</style>