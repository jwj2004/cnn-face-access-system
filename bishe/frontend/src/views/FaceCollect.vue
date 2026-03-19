<template>
  <div class="face-collect-layout">
    <!-- 侧边栏 -->
    <aside class="sidebar">
      <div class="sidebar-header">
        <h2>人脸管理系统</h2>
      </div>
      <nav class="sidebar-nav">
        <ul>
          <li class="nav-item active">
            <router-link to="/face/collect" class="nav-link">
              <i class="icon-collect"></i>
              <span>人脸采集</span>
            </router-link>
          </li>
          <li class="nav-item">
            <router-link to="/face/recognize" class="nav-link">
              <i class="icon-recognize"></i>
              <span>人脸识别</span>
            </router-link>
          </li>
          <!-- 已移除：智能客服跳转项 -->
          <li class="nav-item">
            <a href="javascript:;" class="nav-link" @click="logout">
              <i class="icon-logout"></i>
              <span>退出登录</span>
            </a>
          </li>
        </ul>
      </nav>
    </aside>

    <!-- 主内容区域 -->
    <main class="main-content">
      <div class="face-collect-page">
        <div class="card">
          <h2>人脸采集</h2>

          <!-- 摄像头采集区域 -->
          <div class="camera-section">
            <h3>方式一：使用摄像头采集</h3>
            <p class="tip">请保持正对摄像头，表情自然，光线明亮</p>
            <div class="camera-container">
              <div class="camera-preview">
                <video
                  ref="videoRef"
                  autoplay
                  playsinline
                  muted
                  v-if="cameraOn"
                  class="video-player"
                  style="background: #000; border-radius: 6px; display: block; margin: 0 auto;"
                ></video>
                <div class="camera-placeholder" v-else>点击"打开摄像头"开始采集</div>
              </div>
              <div class="capture-preview">
                <p>采集预览：</p>
                <div class="preview-box">
                  <img v-if="previewUrl" :src="previewUrl" alt="采集预览" class="preview-img">
                  <span v-else>暂无预览</span>
                </div>
              </div>
            </div>
            <div class="camera-controls">
              <button @click="toggleCamera" class="btn primary">
                {{ cameraOn ? '关闭摄像头' : '打开摄像头' }}
              </button>
              <button @click="captureImage" class="btn primary" :disabled="!cameraOn">
                截图采集
              </button>
            </div>
          </div>

          <!-- 本地上传区域 -->
          <div class="upload-section">
            <h3>方式二：上传本地照片</h3>
            <p class="tip">支持JPG/PNG格式，建议上传正面清晰的人脸照片（≤5MB）</p>
            <div class="file-upload">
              <input
                type="file"
                accept="image/jpeg,image/png"
                @change="handleFileChange"
                ref="fileInput"
                class="file-input"
              >
              <span class="file-name">{{ fileName || '未选择文件' }}</span>
            </div>
            <button @click="uploadFace" class="btn primary" :disabled="!file && !previewUrl">
              {{ isUploading ? '上传中...' : '上传采集' }}
            </button>
          </div>

          <!-- 提示信息 -->
          <div class="message error" v-if="errorMsg">{{ errorMsg }}</div>
          <div class="message success" v-if="successMsg">{{ successMsg }}</div>

          <!-- 采集记录区域 -->
          <div class="records-section">
            <h3>我的采集记录</h3>
            <button @click="fetchRecords" class="btn primary small" :disabled="isLoading">
              {{ isLoading ? '加载中...' : '刷新记录' }}
            </button>

            <div class="records-table" v-if="records.length">
              <table>
                <thead>
                  <tr>
                    <th>预览</th>
                    <th>记录ID</th>
                    <th>上传时间</th>
                    <th>操作</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="record in records" :key="record.id">
                    <td>
                      <img
                        :src="getImageUrl(record.image)"
                        alt="人脸照片"
                        class="record-img"
                        @error="handleImageError($event)"
                      >
                    </td>
                    <td>{{ record.id }}</td>
                    <td>{{ formatTime(record.created_at) }}</td>
                    <td>
                      <button @click="deleteRecord(record.id)" class="btn danger small">
                        删除
                      </button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div class="empty-state" v-else>
              {{ isLoading ? '加载中...' : (records === null ? '请点击刷新记录' : '暂无采集记录') }}
            </div>
          </div>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch, nextTick } from "vue";
import { useRouter } from "vue-router";
// ✅ 导入封装的face接口
import faceApi from '@/api/face.js'

// 基础配置
const router = useRouter();
// ✅ 图片路径拼接用的基础地址
const API_BASE_URL = "http://127.0.0.1:8000";

// 核心状态管理
const [cameraOn, previewUrl, file, fileName] = [ref(false), ref(""), ref(null), ref("")];
const [records, isLoading, isUploading] = [ref([]), ref(false), ref(false)];
const [errorMsg, successMsg] = [ref(""), ref("")];
let mediaStream = null;

// 退出登录
const logout = () => {
  if (confirm("确定要退出登录吗？")) {
    localStorage.clear();
    router.push("/login");
  }
};

// 生命周期
onMounted(() => {
  checkCameraSupport();
  fetchRecords();
});

onBeforeUnmount(() => {
  if (cameraOn.value) stopCamera();
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value);
  mediaStream = null;
});

// 提示自动消失
watch([errorMsg, successMsg], () => {
  if (errorMsg.value || successMsg.value) {
    setTimeout(() => {
      errorMsg.value = "";
      successMsg.value = "";
    }, 3000);
  }
});

// 摄像头相关
const checkCameraSupport = () => {
  if (!navigator.mediaDevices?.getUserMedia) {
    errorMsg.value = "您的浏览器不支持摄像头访问，请更换Chrome/Firefox/Edge最新版";
    return false;
  }
  return true;
};

const toggleCamera = async () => {
  if (cameraOn.value) return stopCamera();
  if (!checkCameraSupport()) return;

  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({
      video: { width: 400, height: 300 },
      audio: false
    });

    cameraOn.value = true;
    await nextTick();

    videoRef.value.srcObject = mediaStream;
    await videoRef.value.play().catch(() => {}); // 忽略自动播放错误
  } catch (err) {
    errorMsg.value = `打开摄像头失败：${err.name === "NotAllowedError" ? "您拒绝了摄像头权限" : err.message}`;
    stopCamera();
  }
};

const stopCamera = () => {
  mediaStream?.getTracks().forEach(track => track.stop());
  cameraOn.value = false;
  resetPreview();
};

const captureImage = () => {
  if (!cameraOn.value || !mediaStream) {
    errorMsg.value = "摄像头未正常打开，无法截图";
    return;
  }

  try {
    const canvas = document.createElement("canvas");
    canvas.width = videoRef.value.videoWidth || 400;
    canvas.height = videoRef.value.videoHeight || 300;
    canvas.getContext("2d").drawImage(videoRef.value, 0, 0);

    canvas.toBlob(blob => {
      if (!blob || blob.size < 1024) {
        errorMsg.value = "截图失败：图片为空，请确保摄像头画面正常";
        return;
      }
      resetPreview();
      file.value = new File([blob], "camera-capture.jpg", { type: "image/jpeg" });
      previewUrl.value = URL.createObjectURL(file.value);
      successMsg.value = "截图成功，可点击上传";
    }, "image/jpeg", 0.8);
  } catch (err) {
    errorMsg.value = "截图失败：" + err.message;
  }
};

// 文件上传
const handleFileChange = (e) => {
  const selectedFile = e.target.files?.[0];
  if (!selectedFile) return resetFile();

  const validTypes = ["image/jpeg", "image/png"];
  if (!validTypes.includes(selectedFile.type)) {
    errorMsg.value = "文件格式错误：仅支持JPG/PNG格式";
    return resetFile();
  }

  if (selectedFile.size > 5 * 1024 * 1024) {
    errorMsg.value = "文件过大：请上传小于5MB的图片";
    return resetFile();
  }

  resetPreview();
  file.value = selectedFile;
  fileName.value = selectedFile.name;
  previewUrl.value = URL.createObjectURL(selectedFile);
  errorMsg.value = "";
};

// 核心操作：上传/获取/删除记录
const uploadFace = async () => {
  if (!file.value) return errorMsg.value = "请先选择或采集图片";

  try {
    isUploading.value = true;
    const formData = new FormData();
    formData.append("image", file.value);
    // ✅ 调用封装的上传接口
    const res = await faceApi.uploadFaceSample(formData);

    successMsg.value = res?.message || "人脸采集成功！";
    resetFile();
    resetPreview();
    fileInput.value.value = "";
    await fetchRecords(); // 上传成功后刷新记录
  } catch (err) {
    errorMsg.value = err?.message || "上传失败";
  } finally {
    isUploading.value = false;
  }
};

const fetchRecords = async () => {
  try {
    isLoading.value = true;
    // ✅ 调用封装的列表接口
    const res = await faceApi.getFaceSampleList();

    // 兼容后端返回格式
    if (res?.code === 200 && res?.data) {
      records.value = res.data.results || [];
    } else if (Array.isArray(res)) {
      records.value = res;
    } else {
      records.value = [];
    }
  } catch (err) {
    errorMsg.value = err?.message || "获取记录失败";
    records.value = [];
    console.error("获取记录失败：", err);
  } finally {
    isLoading.value = false;
  }
};

const deleteRecord = async (id) => {
  if (!confirm("确定要删除这条采集记录吗？")) return;
  try {
    // ✅ 调用封装的删除接口
    await faceApi.deleteFaceSample(id);
    successMsg.value = "记录删除成功";
    await fetchRecords();
  } catch (err) {
    errorMsg.value = err?.message || "删除失败";
  }
};

// 辅助函数
const resetPreview = () => {
  if (previewUrl.value) URL.revokeObjectURL(previewUrl.value);
  previewUrl.value = "";
};

const resetFile = () => {
  file.value = null;
  fileName.value = "";
};

const getImageUrl = (imagePath) => {
  if (!imagePath) return "data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iMTAwIiBoZWlnaHQ9IjEwMCIgdmlld0JveD0iMCAwIDEwMCAxMDAiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+PGNpcmNsZSBjeD0iNTAiIGN5PSI1MCIgcj0iNTAiIGZpbGw9IiM4MDgwODAiLz48cGF0aCBkPSJNNTAgMjVWNjUiIHN0cm9rZT0iI0ZGRiIgc3Ryb2tlLXdpZHRoPSIyIi8+PHBhdGggZD0iTTY1IDUwSDM1UzUwIDI1IDUwIDI1UzY1IDUwIDY1IDUweiIgZmlsbD0id2hpdGUiIHN0cm9rZT0iI0ZGRiIgc3Ryb2tlLXdpZHRoPSIyIi8+PC9zdmc+";

  // 兼容后端返回的图片路径格式
  if (imagePath.startsWith("http")) {
    return imagePath;
  } else if (imagePath.startsWith("/media/")) {
    return `${API_BASE_URL}${imagePath}`;
  } else {
    return `${API_BASE_URL}/media/${imagePath}`;
  }
};

const handleImageError = (e) => {
  e.target.src = getImageUrl("");
};

const formatTime = (timeStr) => {
  if (!timeStr) return "未知时间";
  try {
    return new Date(timeStr).toLocaleString("zh-CN", {
      year: "numeric", month: "2-digit", day: "2-digit",
      hour: "2-digit", minute: "2-digit"
    });
  } catch (err) {
    return timeStr;
  }
};

// 模板引用
const videoRef = ref(null);
const fileInput = ref(null);
</script>

<style scoped>
/* 核心样式保留，精简冗余样式 */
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

.face-collect-page {
  min-height: 100vh;
  padding: 20px;
  box-sizing: border-box;
  background: url('@/assets/images/face.jpg') center/cover fixed;
  position: relative;
}

.face-collect-page::before {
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
  position: relative;
  z-index: 1;
}

h2 {
  text-align: center;
  color: #1f2937;
  margin: 0 0 24px;
  font-size: 20px;
  font-weight: 600;
}

h3 {
  color: #374151;
  margin: 20px 0 12px;
  font-size: 16px;
  font-weight: 500;
}

.tip {
  color: #6b7280;
  font-size: 14px;
  margin: 0 0 16px;
}

/* 摄像头区域 */
.camera-container {
  display: flex;
  gap: 20px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.camera-preview {
  flex: 1;
  min-width: 300px;
}

.video-player {
  width: 400px;
  height: 300px;
  object-fit: cover;
}

.camera-placeholder {
  width: 400px;
  height: 300px;
  border: 1px dashed #d1d5db;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #9ca3af;
  background: #f9fafb;
  margin: 0 auto;
}

.capture-preview {
  flex: 0 0 180px;
}

.preview-box {
  width: 180px;
  height: 180px;
  border: 1px dashed #d1d5db;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background: #f9fafb;
}

.preview-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.camera-controls {
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
  margin-top: 10px;
}

/* 上传区域 */
.upload-section {
  margin-bottom: 32px;
  padding-bottom: 20px;
  border-bottom: 1px solid #e5e7eb;
}

.file-upload {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.file-input {
  padding: 8px;
  border: 1px solid #d1d5db;
  border-radius: 4px;
  cursor: pointer;
}

.file-name {
  color: #4b5563;
  font-size: 14px;
  flex: 1;
}

/* 按钮样式 */
.btn {
  padding: 8px 16px;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 14px;
  transition: background-color 0.2s;
}

.btn.primary {
  background-color: #2563eb;
  color: white;
}

.btn.primary:hover:not(:disabled) {
  background-color: #1d4ed8;
}

.btn.primary:disabled {
  background-color: #93c5fd;
  cursor: not-allowed;
  opacity: 0.8;
}

.btn.danger {
  background-color: #dc2626;
  color: white;
}

.btn.danger:hover {
  background-color: #b91c1c;
}

.btn.small {
  padding: 4px 10px;
  font-size: 12px;
}

/* 提示信息 */
.message {
  padding: 10px 16px;
  border-radius: 4px;
  margin: 16px 0;
  font-size: 14px;
  text-align: center;
}

.message.error {
  background: #fee2e2;
  color: #b91c1c;
  border: 1px solid #fecaca;
}

.message.success {
  background: #dcfce7;
  color: #16a34a;
  border: 1px solid #bbf7d0;
}

/* 记录区域 */
.records-section {
  margin-top: 20px;
}

.records-table {
  margin-top: 16px;
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
}

th, td {
  padding: 10px 12px;
  text-align: left;
  border-bottom: 1px solid #e5e7eb;
}

th {
  background: #f9fafb;
  color: #374151;
  font-size: 14px;
}

td {
  color: #4b5563;
  font-size: 14px;
}

.record-img {
  width: 60px;
  height: 60px;
  border-radius: 4px;
  object-fit: cover;
}

.empty-state {
  padding: 40px;
  text-align: center;
  color: #9ca3af;
  font-size: 14px;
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

  .camera-container {
    flex-direction: column;
  }

  .video-player, .camera-placeholder {
    width: 320px;
    height: 240px;
  }
}
</style>