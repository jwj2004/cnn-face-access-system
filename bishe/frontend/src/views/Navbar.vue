<template>
  <div class="navbar">
    <a href="#/face/collect" class="nav-item">人脸采集</a>
    <a href="#/face/recognize" class="nav-item">人脸识别</a>
    <a href="#/admin/records" class="nav-item">管理员记录</a>
    <a href="#/chat" class="nav-item">智能客服</a> <!-- 新增入口 -->
    <button class="logout-btn" @click="logout">退出登录</button>
  </div>
</template>

<script setup>
import { stopSpeak } from '@/utils/voice'; // 导入停止播报函数

// 退出登录逻辑
const logout = () => {
  stopSpeak(); // 退出时停止语音播报
  localStorage.clear(); // 清空Token
  window.location.href = '#/login'; // 跳登录页
  alert('退出登录成功');
};
</script>

<style scoped>
.navbar {
  background-color: #409eff;
  padding: 0 20px;
  height: 50px;
  display: flex;
  align-items: center;
  gap: 20px;
  margin-bottom: 20px;
}

.nav-item {
  color: white;
  text-decoration: none;
  font-size: 14px;
}

.nav-item:hover {
  color: #ffd04b;
}

.logout-btn {
  margin-left: auto;
  padding: 6px 12px;
  background-color: white;
  color: #409eff;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 14px;
}

.logout-btn:hover {
  background-color: #f0f9ff;
}
</style>