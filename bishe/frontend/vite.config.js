/**
 * Vite 项目配置文件
 * 适配 Vite 5+ 版本，支持 Vue 3、路径别名、接口代理、环境变量等核心配置
 */
import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
// Vite 5+ 推荐使用 node:path 协议导入内置模块（ESM 规范）
import path from "node:path";

// https://vitejs.dev/config/
export default defineConfig({
  // 插件配置：启用 Vue 3 单文件组件支持
  plugins: [vue()],

  // 路径解析配置（核心：配置 @ 别名指向 src 目录）
  resolve: {
    alias: {
      // process.cwd() 获取项目根目录，适配不同运行环境（替代 __dirname，兼容 ESM）
      "@": path.resolve(process.cwd(), "src")
    }
  },

  // 开发服务器配置
  server: {
    port: 5173, // 开发服务器端口（默认5173，可自定义）
    open: true, // 启动服务后自动打开浏览器
    cors: true, // 允许跨域请求（解决前端跨域问题）
    // 接口代理配置（解决后端接口跨域）
    proxy: {
      // 匹配以 /api 开头的请求，转发到后端服务
      "/api": {
        target: process.env.VITE_API_BASE_URL || "http://localhost:8000", // 后端接口基地址
        changeOrigin: true, // 开启跨域源模拟
        secure: false, // 允许非 HTTPS 代理（本地开发常用）
        // 可选：重写路径（如果后端接口不需要 /api 前缀，可取消注释）
        // rewrite: (path) => path.replace(/^\/api/, '')
      },
      // 匹配以 /media 开头的请求（如后端媒体文件）
      "/media": {
        target: process.env.VITE_API_BASE_URL || "http://localhost:8000",
        changeOrigin: true,
        secure: false,
        rewrite: (path) => path // 不修改路径，直接转发
      }
    }
  },

  // 构建配置（生产环境打包）
  build: {
    outDir: "dist", // 打包输出目录（默认dist）
    assetsDir: "assets", // 静态资源存放目录
    sourcemap: false, // 关闭生产环境sourcemap（减小打包体积）
    chunkSizeWarningLimit: 1000, // 代码块体积警告阈值（默认500k，调大避免不必要的警告）
    // 可选：压缩配置（默认已开启，可自定义）
    // minify: "terser",
    // terserOptions: {
    //   compress: {
    //     drop_console: true, // 生产环境移除console.log
    //     drop_debugger: true // 生产环境移除debugger
    //   }
    // }
  },

  // 环境变量配置
  envDir: path.resolve(process.cwd(), "./"), // 指定环境变量文件目录（项目根目录）
  envPrefix: "VITE_", // 仅识别以 VITE_ 开头的环境变量（默认值，可省略）

  // 全局变量定义（兜底方案：避免部分依赖使用 process.env 时报错）
  define: {
    "process.env": {}
  }
});