<template>
  <RouterView />
  <!-- 全局挂载智能客服悬浮窗 -->
  <ChatBot />
</template>

<script setup>
import { RouterView } from "vue-router";
// 核心修正：路径改为 ./views/ChatBot.vue（对应views目录下的文件）
import ChatBot from './views/ChatBot.vue';
</script>

<style scoped>
/* 清空全局样式冲突，保留基础布局 */
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}
html, body {
  height: 100vh;
  width: 100vw;
  overflow: auto; /* 关键：允许页面滚动，避免悬浮窗被截断 */
}
</style>