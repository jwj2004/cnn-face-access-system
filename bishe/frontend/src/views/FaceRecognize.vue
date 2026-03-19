<template>
  <div class="face-collect-layout">
    <!-- 侧边栏 -->
    <aside class="sidebar">
      <div class="sidebar-header">
        <h2>人脸管理系统</h2>
      </div>
      <nav class="sidebar-nav">
        <ul>
          <li class="nav-item">
            <router-link to="/face/collect" class="nav-link">
              <i class="icon-collect"></i>
              <span>人脸采集</span>
            </router-link>
          </li>
          <li class="nav-item active">
            <router-link to="/face/recognize" class="nav-link">
              <i class="icon-recognize"></i>
              <span>人脸识别</span>
            </router-link>
          </li>
          <li class="nav-item">
            <a href="javascript:;" class="nav-link" @click="showLogoutConfirm">
              <i class="icon-logout"></i>
              <span>退出登录</span>
            </a>
          </li>
        </ul>
      </nav>
    </aside>

    <!-- 主内容区域 -->
    <main class="main-content">
      <div class="recognize-page">
        <div class="card">
          <h2>人脸识别</h2>
          <p>可以上传图片或通过摄像头截图进行识别。</p>

          <!-- 方式一：摄像头识别 -->
          <div class="section">
            <h3>方式一：摄像头识别</h3>
            <p class="tip">点击“打开摄像头”，调整好姿势后点击“截图识别”。</p>

            <div class="camera-row">
              <div class="camera-box">
                <video
                  v-if="cameraOn"
                  ref="videoRef"
                  autoplay
                  muted
                  playsinline
                  class="video"
                  style="width: 100%; height: 260px; object-fit: cover;"
                ></video>
                <div v-else class="camera-placeholder">摄像头已关闭</div>
              </div>

              <div class="preview-box">
                <p>识别预览：</p>
                <div class="preview-frame">
                  <img v-if="previewUrl" :src="previewUrl" alt="预览" />
                  <span v-else>暂无预览</span>
                </div>
              </div>
            </div>

            <div class="btn-row">
              <button class="btn" @click="toggleCamera">
                {{ cameraOn ? "关闭摄像头" : "打开摄像头" }}
              </button>
              <button
                class="btn primary"
                @click="onCaptureRecognize"
                :disabled="!cameraOn || loading"
              >
                {{ loading && fromCamera ? "识别中..." : "截图识别" }}
              </button>
            </div>
          </div>

          <!-- 方式二：上传图片识别 -->
          <div class="section">
            <h3>方式二：上传图片识别</h3>

            <div class="form-group">
              <label>选择图片文件</label>
              <input type="file" accept="image/*" @change="onFileChange" />
            </div>

            <button
              class="btn primary"
              @click="onRecognize"
              :disabled="!file || loading"
            >
              {{ loading && !fromCamera ? "识别中..." : "开始识别" }}
            </button>
          </div>

          <p v-if="error" class="error-text">{{ error }}</p>

          <!-- 识别失败提示 -->
          <div v-if="result && !result.recognized" class="result-box fail-tip">
            <span class="fail-icon">❌</span>
            <span class="fail-text">未识别到用户，请重试</span>
          </div>
        </div>
      </div>
    </main>

    <!-- 自定义退出登录确认悬浮窗 -->
    <div v-if="showConfirm" class="confirm-overlay" @click="hideLogoutConfirm">
      <div class="confirm-popup" @click.stop>
        <p class="confirm-text">确定要退出登录吗？</p>
        <div class="confirm-buttons">
          <button class="btn confirm-cancel" @click="hideLogoutConfirm">取消</button>
          <button class="btn confirm-ok" @click="doLogout">确定</button>
        </div>
      </div>
    </div>

    <!-- 人脸识别成功欢迎弹窗 -->
    <div v-if="showWelcome" class="welcome-overlay">
      <div class="welcome-popup">
        <div class="welcome-icon">🎉</div>
        <p class="welcome-text">人脸识别成功，欢迎{{ result?.username || '您' }}！</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onBeforeUnmount, nextTick } from "vue";
import { useRouter } from "vue-router";
import { recognizeFace } from "../api/http";

const router = useRouter();
const file = ref(null);
const loading = ref(false);
const error = ref("");
const result = ref(null);

// 区分是摄像头识别还是上传识别
const fromCamera = ref(false);

// 摄像头相关
const videoRef = ref(null);
const cameraOn = ref(false);
const previewUrl = ref("");
let mediaStream = null;

// 确认弹窗状态
const showConfirm = ref(false);
// 欢迎弹窗状态
const showWelcome = ref(false);

// 显示退出确认
const showLogoutConfirm = () => {
  showConfirm.value = true;
};

// 隐藏退出确认
const hideLogoutConfirm = () => {
  showConfirm.value = false;
};

// 执行退出登录
const doLogout = () => {
  hideLogoutConfirm();
  localStorage.clear();
  router.push("/login");
};

// 显示欢迎弹窗并自动跳转
const showWelcomePopup = () => {
  showWelcome.value = true;
  // 3秒后关闭弹窗并跳转到登录页
  setTimeout(() => {
    showWelcome.value = false;
    doLogout(); // 复用退出登录逻辑，直接返回主页
  }, 3000);
};

function resetPreview() {
  if (previewUrl.value) {
    try {
      URL.revokeObjectURL(previewUrl.value);
    } catch (e) {
      console.warn("清理预览URL失败：", e);
    }
    previewUrl.value = "";
  }
}

async function toggleCamera() {
  if (cameraOn.value) {
    if (mediaStream) {
      mediaStream.getTracks().forEach((t) => t.stop());
      mediaStream = null;
    }
    cameraOn.value = false;
    resetPreview();
    return;
  }

  try {
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error("当前浏览器不支持摄像头访问，请更换浏览器。");
    }
    // 获取摄像头流
    mediaStream = await navigator.mediaDevices.getUserMedia({
      video: {
        width: { ideal: 640 },
        height: { ideal: 480 },
        facingMode: "user",
        frameRate: { ideal: 30 }
      }
    });

    // 先标记摄像头开启，让video元素渲染
    cameraOn.value = true;
    // 等待DOM更新完成
    await nextTick();

    if (videoRef.value) {
      // 清空原有流，避免冲突
      videoRef.value.srcObject = null;
      videoRef.value.srcObject = mediaStream;
      // 显式调用play，解决自动播放策略限制
      try {
        await videoRef.value.play();
      } catch (playErr) {
        console.warn("视频自动播放失败（浏览器策略）：", playErr);
      }
    }
    error.value = "";
  } catch (e) {
    cameraOn.value = false; // 出错时重置状态
    error.value = e.message || "打开摄像头失败";
    console.error("摄像头开启错误：", e);
  }
}

// 上传文件识别
function onFileChange(e) {
  const f = e.target.files[0];
  file.value = f || null;
  fromCamera.value = false;

  // 上传文件时也显示预览
  if (f) {
    resetPreview();
    previewUrl.value = URL.createObjectURL(f);
  } else {
    resetPreview();
  }
}

// 核心修改：重构识别逻辑，兼容后端多层级返回格式
async function doRecognize(currentFile) {
  if (!currentFile) return;
  error.value = "";
  result.value = null;
  loading.value = true;
  try {
    const formData = new FormData();
    formData.append("image", currentFile);

    // 调用识别接口并打印原始返回（关键调试）
    const res = await recognizeFace(formData);
    console.log("[人脸识别] 后端原始返回：", res);

    // 兼容后端两种返回格式：
    // 格式1：直接返回data（旧逻辑）
    // 格式2：res.data 包含 code/message/data（通用接口格式）
    let responseData = {};
    if (res.code !== undefined && res.data !== undefined) {
      // 通用接口格式：取res.data作为识别结果
      responseData = res.data || {};
    } else {
      // 旧格式：直接使用返回值
      responseData = res || {};
    }

    // 标准化识别结果（确保字段存在，避免前端报错）
    result.value = {
      recognized: !!responseData.recognized, // 强制转布尔值
      username: responseData.user?.name || responseData.username || "",
      confidence: responseData.confidence || null,
      record_id: responseData.record_id || ""
    };

    // 调试：打印最终解析的结果
    console.log("[人脸识别] 解析后结果：", result.value);

    // 识别成功：弹出欢迎弹窗并自动跳转
    if (result.value.recognized) {
      showWelcomePopup();
    }

  } catch (e) {
    console.error("识别错误:", e);
    error.value = `识别失败：${e.message || "服务器错误或未检测到人脸"}`;
  } finally {
    loading.value = false;
  }
}

async function onRecognize() {
  fromCamera.value = false;
  await doRecognize(file.value);
}

// 摄像头截图并识别 - 保留原有修复逻辑
async function onCaptureRecognize() {
  if (!cameraOn.value || !videoRef.value || !mediaStream) {
    error.value = "摄像头未正常开启，无法截图";
    return;
  }

  try {
    // 校验视频轨道是否活跃
    const videoTrack = mediaStream.getVideoTracks()[0];
    if (videoTrack.readyState !== "live") {
      error.value = "摄像头流已中断，请重新打开摄像头";
      return;
    }

    const video = videoRef.value;
    // 使用视频实际分辨率，避免截图空白
    const canvasWidth = video.videoWidth || video.clientWidth;
    const canvasHeight = video.videoHeight || video.clientHeight;

    const canvas = document.createElement("canvas");
    canvas.width = canvasWidth;
    canvas.height = canvasHeight;
    const ctx = canvas.getContext("2d");

    // 确保视频已加载完成再截图
    if (video.readyState < 2) {
      error.value = "视频未加载完成，请稍等再试";
      return;
    }

    // 绘制视频帧到画布
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

    // 生成Blob并处理
    canvas.toBlob(async (blob) => {
      if (!blob || blob.size < 1024) {
        error.value = "截图失败：无法生成有效图片文件";
        return;
      }

      resetPreview();
      const captureFile = new File([blob], "camera-recognize.jpg", {
        type: "image/jpeg"
      });

      // 生成预览URL并赋值，确保预览区显示
      previewUrl.value = URL.createObjectURL(captureFile);
      fromCamera.value = true;

      // 执行识别
      await doRecognize(captureFile);
    }, "image/jpeg", 0.85);
  } catch (e) {
    console.error("截图识别错误：", e);
    error.value = "截图识别失败：" + e.message;
  }
}

onBeforeUnmount(() => {
  if (mediaStream) {
    mediaStream.getTracks().forEach((t) => {
      t.stop();
      t.onended = null; // 清理事件监听
    });
    mediaStream = null;
  }
  resetPreview();
  cameraOn.value = false;
});
</script>

<style scoped>
/* 核心布局样式（与人脸采集页面保持一致） */
.face-collect-layout {
  display: flex;
  min-height: 100vh;
  width: 100%;
}

.sidebar {
  width: 220px;
  background: rgba(15, 23, 42, 0.95);
  color: white;
  height: 100vh;
  position: fixed;
  top: 0;
  left: 0;
  z-index: 100;
  box-shadow: 2px 0 10px rgba(0, 0, 0, 0.1);
}

.sidebar-header {
  padding: 20px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.sidebar-header h2 {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
}

.sidebar-nav ul {
  list-style: none;
  padding: 10px 0;
  margin: 0;
}

.nav-item {
  margin: 5px 0;
}

.nav-link {
  display: flex;
  align-items: center;
  padding: 12px 20px;
  color: rgba(255, 255, 255, 0.8);
  text-decoration: none;
  border-left: 3px solid transparent;
  transition: all 0.2s;
}

.nav-link:hover {
  background: rgba(255, 255, 255, 0.1);
  color: white;
}

.nav-item.active .nav-link {
  border-left-color: #2563eb;
  background: rgba(37, 99, 235, 0.2);
  color: white;
}

.nav-link i {
  margin-right: 10px;
  font-size: 16px;
}

/* 图标简化 */
.icon-collect::before { content: "📷"; }
.icon-recognize::before { content: "🔍"; }
.icon-logout::before { content: "🚪"; }

/* 主内容区 */
.main-content {
  flex: 1;
  margin-left: 220px;
  width: calc(100% - 220px);
}

/* 原人脸识别页面样式（保持不变） */
.recognize-page {
  min-height: 100vh;
  padding: 20px;
  box-sizing: border-box;
  background: url('@/assets/images/face.jpg') center/cover fixed;
  position: relative;
}

.recognize-page::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.3);
  z-index: 0;
}

.card {
  max-width: 900px;
  margin: 20px auto;
  padding: 24px;
  background: rgba(255, 255, 255, 0.9);
  border-radius: 12px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
  backdrop-filter: blur(8px);
  z-index: 1;
  position: relative;
}

.section {
  margin-bottom: 24px;
  border-bottom: 1px solid #e5e7eb;
  padding-bottom: 16px;
}
.section:last-of-type {
  border-bottom: none;
}
h2 {
  margin-bottom: 12px;
  color: #1f2937;
  font-weight: 600;
}
h3 {
  font-size: 16px;
  margin-bottom: 8px;
  color: #374151;
  font-weight: 500;
}
.tip {
  font-size: 13px;
  color: #6b7280;
  margin-bottom: 12px;
}
.camera-row {
  display: flex;
  gap: 16px;
  flex-wrap: wrap;
}
.camera-box {
  flex: 1;
  min-width: 280px;
}
.video {
  width: 100%;
  border-radius: 6px;
  background: #000;
  min-height: 260px;
}
.camera-placeholder {
  width: 100%;
  height: 260px;
  border-radius: 6px;
  border: 1px dashed #d1d5db;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #9ca3af;
  background: #f9fafb;
}
.preview-box {
  flex: 0 0 180px;
}
.preview-frame {
  width: 160px;
  height: 160px;
  border: 1px dashed #d1d5db;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background: #f9fafb;
}
.preview-frame img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.preview-frame span {
  color: #9ca3af;
  font-size: 12px;
}
.btn-row {
  margin-top: 10px;
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}
.form-group {
  margin-bottom: 12px;
}
.btn {
  padding: 8px 16px;
  border-radius: 4px;
  border: 1px solid #d1d5db;
  background: #e5e7eb;
  cursor: pointer;
  font-size: 14px;
  transition: all 0.2s;
}
.btn:hover:not(:disabled) {
  background: #d1d5db;
}
.btn.primary {
  background: #2563eb;
  border-color: #2563eb;
  color: #fff;
}
.btn.primary:hover:not(:disabled) {
  background: #1d4ed8;
}
.btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.error-text {
  color: #b91c1c;
  margin-top: 10px;
  font-size: 14px;
}

/* 识别失败提示样式 */
.result-box {
  margin-top: 16px;
  padding: 12px;
  border-radius: 8px;
  background: #fef2f2;
  border: 1px solid #fecaca;
}
.fail-tip {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  color: #b91c1c;
}
.fail-icon {
  font-size: 20px;
}

/* 自定义确认弹窗样式 */
.confirm-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.4);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}
.confirm-popup {
  background: white;
  padding: 20px 24px;
  border-radius: 8px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
  min-width: 280px;
  max-width: 360px;
}
.confirm-text {
  margin: 0 0 16px;
  font-size: 15px;
  color: #374151;
  text-align: center;
}
.confirm-buttons {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
}
.confirm-cancel {
  background: #e5e7eb;
  border-color: #d1d5db;
  color: #374151;
}
.confirm-ok {
  background: #2563eb;
  border-color: #2563eb;
  color: white;
}

/* 人脸识别成功欢迎弹窗样式 */
.welcome-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10000; /* 比退出弹窗层级更高 */
  animation: fadeIn 0.3s ease;
}
.welcome-popup {
  background: white;
  padding: 30px 40px;
  border-radius: 12px;
  box-shadow: 0 8px 30px rgba(0, 0, 0, 0.2);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  animation: scaleIn 0.3s ease;
}
.welcome-icon {
  font-size: 48px;
}
.welcome-text {
  margin: 0;
  font-size: 24px;
  font-weight: 600;
  color: #16a34a;
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}
@keyframes scaleIn {
  from { transform: scale(0.8); opacity: 0; }
  to { transform: scale(1); opacity: 1; }
}

/* 响应式适配 */
@media (max-width: 768px) {
  .sidebar {
    width: 60px;
  }

  .sidebar-header h2, .nav-link span {
    display: none;
  }

  .nav-link {
    justify-content: center;
    padding: 12px 0;
  }

  .nav-link i {
    margin-right: 0;
    font-size: 18px;
  }

  .main-content {
    margin-left: 60px;
    width: calc(100% - 60px);
  }

  .camera-row {
    flex-direction: column;
  }
  .preview-box {
    margin-top: 12px;
  }

  .welcome-popup {
    padding: 20px 24px;
  }
  .welcome-text {
    font-size: 20px;
  }
}
</style>