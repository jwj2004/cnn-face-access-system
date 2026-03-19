import { createApp } from "vue";
import App from "./App.vue";
import router from "./router"; // 路由实例
import "./style.css"; // 全局样式

// 1. 引入必要依赖（确保依赖已通过 npm install 安装）
import ElementPlus from "element-plus"; // Element Plus组件库
import "element-plus/dist/index.css"; // Element Plus核心样式
import { createPinia } from "pinia"; // Pinia状态管理核心
import zhCn from "element-plus/es/locale/lang/zh-cn"; // Element Plus中文语言包

// 创建Vue3应用实例（核心步骤）
const app = createApp(App);

// 2. 初始化Pinia状态管理（必须在挂载前完成）
const pinia = createPinia();
app.use(pinia);

// 3. 全局注册Element Plus组件库
// 配置中文语言+默认尺寸，解决组件英文/样式异常问题
app.use(ElementPlus, {
  locale: zhCn, // 强制设置中文，避免浏览器语言影响
  size: "default" // 全局组件尺寸（可选值：large / default / small）
});

// 4. 全局错误捕获：兜底处理Vue运行时错误，防止页面白屏
// 覆盖Vue默认的错误处理逻辑，捕获组件渲染/事件等错误
app.config.errorHandler = (err, instance, info) => {
  // 开发环境：控制台打印详细错误信息，便于调试
  console.error("【Vue运行时错误】======= 开始 =======");
  console.error("错误信息：", err?.message);
  console.error("错误堆栈：", err?.stack);
  console.error("错误位置：", info); // 如：setup函数、生命周期钩子等
  console.error("关联组件：", instance);
  console.error("【Vue运行时错误】======= 结束 =======");

  // 生产环境：给用户友好提示（优先用Element Plus，降级到原生alert）
  try {
    // 通过app.config.globalProperties访问全局注册的$message
    app.config.globalProperties.$message({
      type: "error",
      message: `前端运行出错：${err?.message || "未知错误，请刷新重试"}`,
      duration: 5000, // 提示显示5秒
      showClose: true, // 显示关闭按钮
      center: true // 提示居中显示，提升体验
    });
  } catch (e) {
    // 兜底方案：Element Plus未加载时用原生alert
    alert(`前端运行出错：${err?.message || "未知错误，请打开控制台(F12)查看详情"}`);
  }
};

// 5. 全局捕获未处理的Promise错误（如接口请求未catch的错误）
// 避免控制台爆红且用户无感知的问题
window.addEventListener("unhandledrejection", (event) => {
  // 阻止浏览器默认的错误提示
  event.preventDefault();

  // 控制台打印详细信息
  console.error("【未捕获的Promise错误】", event.reason);

  // 用户友好提示
  try {
    app.config.globalProperties.$message.error({
      message: `操作失败：${event.reason?.message || "网络或服务器异常"}`,
      duration: 3000,
      showClose: true
    });
  } catch (e) {
    alert(`操作失败：${event.reason?.message || "网络或服务器异常"}`);
  }
});

// 6. 挂载路由并将应用挂载到DOM节点
// 注意顺序：先挂载路由，再挂载应用，确保路由生效
app.use(router).mount("#app");

// 可选：开发环境提示（生产环境可注释）
console.log("Vue应用初始化完成，已加载：Element Plus / Pinia / 路由");