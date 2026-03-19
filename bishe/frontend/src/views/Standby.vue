<template>
  <div class="standby-container" @click="goToLogin"></div>
</template>

<script setup>
import { useRouter } from "vue-router";

const router = useRouter();

// 点击一次直接跳转到登录页
const goToLogin = () => {
  router.push("/login");
};
</script>

<style scoped>
/* 全屏显示login.jpg背景图，无任何其他元素 */
.standby-container {
  width: 100vw;          /* 宽度占满屏幕 */
  height: 100vh;         /* 高度占满屏幕 */
  margin: 0;
  padding: 0;
  box-sizing: border-box;
  /* 核心：使用指定路径的login.jpg作为背景 */
  background-image: url('@/assets/images/login.jpg');
  background-size: cover;    /* 背景图铺满容器（保持比例） */
  background-position: center;/* 背景图居中显示 */
  background-repeat: no-repeat;/* 不重复 */
  background-attachment: fixed;/* 固定背景，不随滚动移动 */
  cursor: pointer;       /* 鼠标手型，提示可点击 */
}
</style>