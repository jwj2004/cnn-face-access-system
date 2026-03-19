<template>
  <!-- 悬浮容器（拖拽+固定定位） -->
  <div
    class="chatbot-float-container"
    :style="{ top: top + 'px', left: left + 'px' }"
    @mousedown="handleMouseDown"
  >
    <!-- 悬浮主按钮（收起/展开切换） -->
    <div class="chatbot-float-btn" @click="toggleChatPanel">
      <!-- 更贴合客服的图标：对话气泡 -->
      <svg width="28" height="28" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M20 2H4C2.9 2 2 2.9 2 4V22L6 18H20C21.1 18 22 17.1 22 16V4C22 2.9 21.1 2 20 2ZM20 16H6L4 18V4H20V16Z" fill="white"/>
      </svg>
      <!-- 图标下方文字 -->
      <span class="float-btn-text">智能客服</span>
    </div>

    <!-- 智能客服面板（展开/收起 + 可调整大小） -->
    <div
      class="chatbot-container"
      v-show="isPanelOpen"
      :style="{ width: width + 'px', height: height + 'px' }"
    >
      <!-- 顶部标题栏（保留关闭/停止播报按钮） -->
      <div class="chatbot-header">
        <h3>智能客服</h3>
        <div class="header-actions">
          <button class="stop-speak-btn" @click="handleStopSpeak">停止语音播报</button>
          <button class="minimize-btn" @click="toggleChatPanel">收起</button>
          <button class="close-btn" @click="handleClose">关闭</button>
        </div>
      </div>

      <!-- 聊天记录区域 -->
      <div class="chat-history" ref="chatHistoryRef">
        <!-- 系统欢迎语 -->
        <div class="chat-item bot" v-if="messageList.length === 0">
          <div class="avatar">🤖</div>
          <div class="content">
            您好！我是人脸识别门禁系统智能客服，有任何问题都可以问我～<br/>
            例如：人脸识别失败怎么办？如何删除人脸样本？
          </div>
        </div>

        <!-- 聊天消息列表 -->
        <div
          v-for="(msg, index) in messageList"
          :key="index"
          :class="['chat-item', msg.role]"
        >
          <div class="avatar">{{ msg.role === 'user' ? '👤' : '🤖' }}</div>
          <div class="content">
            {{ msg.content }}
            <!-- 新增：后端语音播放按钮（仅机器人消息显示） -->
            <button
              v-if="msg.role === 'bot' && msg.voiceUrl"
              class="voice-play-btn"
              @click="playBackendVoice(msg.voiceUrl, index)"
              :class="{ playing: playingIndex === index }"
            >
              {{ playingIndex === index ? '🔊 播放中' : '🔈 播放语音' }}
            </button>
          </div>
        </div>
      </div>

      <!-- 快捷问题按钮 -->
      <div class="quick-questions">
        <span
          v-for="question in quickQuestions"
          :key="question"
          @click="sendQuickQuestion(question)"
          class="quick-btn"
        >
          {{ question }}
        </span>
      </div>

      <!-- 输入区域 -->
      <div class="chat-input">
        <input
          v-model="inputValue"
          placeholder="请输入您的问题（按回车发送）"
          @keyup.enter="sendMessage"
          class="input-box"
        />
        <button class="send-btn" @click="sendMessage" :disabled="loading">
          {{ loading ? '发送中...' : '发送' }}
        </button>
      </div>

      <!-- 右下角缩放手柄 -->
      <div
        class="resize-handle"
        @mousedown="handleResizeStart"
      ></div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick, onBeforeUnmount } from 'vue';
import { useRouter } from 'vue-router';
import axios from 'axios';

// 路由实例
const router = useRouter();

// ========== 新增：语音播放相关 ==========
const playingIndex = ref(-1); // 当前播放的消息索引
const audioInstances = ref({}); // 存储音频实例，避免重复创建
const VOICE_API_URL = 'http://localhost:8001/text_to_voice'; // ChatTTS服务地址

// ========== 悬浮窗拖拽相关 ==========
const top = ref(80); // 初始顶部距离
const left = ref(30); // 初始左侧距离
const isDragging = ref(false);
const startX = ref(0);
const startY = ref(0);
const isPanelOpen = ref(false); // 面板展开/收起状态

// ========== 面板大小调整相关 ==========
const width = ref(380); // 初始宽度
const height = ref(600); // 初始高度
const isResizing = ref(false);
const startWidth = ref(0);
const startHeight = ref(0);
const minWidth = 300; // 最小宽度
const minHeight = 400; // 最小高度
const maxWidth = 600; // 最大宽度
const maxHeight = 800; // 最大高度

// 响应式数据（原有）
const inputValue = ref('');
const loading = ref(false);
const messageList = ref([]);
const chatHistoryRef = ref(null);
let speechInstance = null;
let isSpeechSupported = true; // 标记浏览器是否支持语音

// 快捷问题列表（和后端QA库对齐）
const quickQuestions = ref([
  '如何注册账号？',
  '人脸识别失败怎么办？',
  '如何删除人脸样本？',
  '如何查看识别记录？',
  '语音播报没声音？'
]);

// ========== 模拟知识库（后端没接口时兜底用） ==========
const mockAnswers = {
  '如何注册账号？': '您可以点击登录页的【注册】按钮，输入用户名、密码、邮箱即可完成注册，注册后自动生成登录Token。',
  '人脸识别失败怎么办？': '1. 确认已上传人脸样本；2. 检测图片需包含清晰正面人脸；3. 系统相似度阈值为0.7，需超过该值才能识别成功；4. 若多次失败可重新采集人脸样本。',
  '如何删除人脸样本？': '在【人脸采集】页面找到要删除的人脸样本，点击样本右侧的删除按钮，确认后即可删除（仅能删除自己的样本）。',
  '如何查看识别记录？': '管理员账号登录后，进入【管理员记录】页面，可查看近7天所有识别记录，支持按「识别状态」「用户ID」筛选，页面会展示总记录数、成功/失败数统计。',
  '语音播报没声音？': '1. 检查ChatTTS服务是否启动（端口8001）；2. 确认后端已安装soundfile依赖；3. 查看浏览器控制台是否有跨域错误。'
};

// ========== 核心配置 ==========
const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';
const api = axios.create({
  baseURL: BASE_URL,
  timeout: 30000,
  headers: { 'Content-Type': 'application/json' }
});

// 请求拦截器（后端需要JWT Token认证）
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('access_token');
    if (token) config.headers.Authorization = `Bearer ${token}`;
    return config;
  },
  (error) => Promise.reject(error)
);

// ========== 新增：调用后端ChatTTS合成语音 ==========
const getBackendVoice = async (text) => {
  try {
    const response = await axios.post(VOICE_API_URL, { text }, {
      timeout: 10000,
      headers: { 'Content-Type': 'application/json' }
    });
    if (response.data.code === 200 && response.data.voice_url) {
      return response.data.voice_url;
    } else {
      console.warn('ChatTTS服务返回异常:', response.data.error);
      return '';
    }
  } catch (error) {
    console.warn('调用ChatTTS服务失败，降级为原生播报:', error);
    return '';
  }
};

// ========== 新增：播放后端合成的语音 ==========
const playBackendVoice = async (voiceUrl, index) => {
  // 停止其他语音播放
  handleStopSpeak();

  if (!voiceUrl) {
    showMessage('warning', '语音文件不存在');
    return;
  }

  try {
    // 创建/复用音频实例
    if (!audioInstances.value[index]) {
      audioInstances.value[index] = new Audio(voiceUrl);
      // 监听播放状态
      audioInstances.value[index].onplay = () => {
        playingIndex.value = index;
      };
      audioInstances.value[index].onended = () => {
        playingIndex.value = -1;
      };
      audioInstances.value[index].onerror = (e) => {
        console.error('音频播放失败:', e);
        playingIndex.value = -1;
        // 降级为原生播报
        const msg = messageList.value[index];
        if (msg) speakText(msg.content);
      };
    }

    // 播放音频
    await audioInstances.value[index].play();
  } catch (error) {
    console.error('播放语音失败:', error);
    playingIndex.value = -1;
    // 降级为原生播报
    const msg = messageList.value[index];
    if (msg) speakText(msg.content);
  }
};

// ========== 语音播报功能（改造：优先后端，降级原生） ==========
const speakText = (text) => {
  if (!isSpeechSupported) return;

  // 停止之前的播报
  if (speechInstance && window.speechSynthesis?.speaking) {
    window.speechSynthesis.cancel();
  }

  if (!window.speechSynthesis) {
    isSpeechSupported = false;
    showMessage('warning', '您的浏览器不支持语音播报功能');
    return;
  }

  try {
    speechInstance = new SpeechSynthesisUtterance(text);
    speechInstance.lang = 'zh-CN';
    speechInstance.rate = 1;
    speechInstance.pitch = 1;
    speechInstance.volume = 1;

    // 监听错误，避免控制台报错
    speechInstance.onerror = (e) => {
      console.warn('语音播报异常:', e);
      isSpeechSupported = false;
    };

    window.speechSynthesis.speak(speechInstance);
  } catch (e) {
    console.warn('语音播报初始化失败:', e);
    isSpeechSupported = false;
  }
};

// ========== 停止语音播放（改造：兼容后端音频） ==========
const handleStopSpeak = () => {
  // 停止后端音频
  playingIndex.value = -1;
  Object.values(audioInstances.value).forEach(audio => {
    if (audio) {
      audio.pause();
      audio.currentTime = 0;
    }
  });

  // 停止原生播报
  if (window.speechSynthesis?.speaking) {
    window.speechSynthesis.cancel();
    speechInstance = null;
  }
};

// ========== 悬浮窗拖拽逻辑（原有） ==========
const toggleChatPanel = () => {
  isPanelOpen.value = !isPanelOpen.value;
  // 展开时自动滚动到底部
  if (isPanelOpen.value) {
    scrollToBottom();
  }
};

const handleMouseDown = (e) => {
  // 只允许拖拽主按钮，面板内部不触发拖拽
  if (e.target.closest('.chatbot-float-btn')) {
    isDragging.value = true;
    startX.value = e.clientX - left.value;
    startY.value = e.clientY - top.value;
    e.preventDefault(); // 阻止默认行为避免选中文字
  }
};

const handleMouseMove = (e) => {
  if (!isDragging.value) return;
  // 计算新位置（限制在可视区域内）
  const newLeft = e.clientX - startX.value;
  const newTop = e.clientY - startY.value;
  // 限制边界
  left.value = Math.max(0, Math.min(window.innerWidth - 60, newLeft));
  top.value = Math.max(0, Math.min(window.innerHeight - 60, newTop));
};

const handleMouseUp = () => {
  isDragging.value = false;
};

// ========== 面板大小调整逻辑（原有） ==========
const handleResizeStart = (e) => {
  isResizing.value = true;
  startWidth.value = width.value;
  startHeight.value = height.value;
  startX.value = e.clientX;
  startY.value = e.clientY;
  e.preventDefault();
};

const handleResizeMove = (e) => {
  if (!isResizing.value) return;
  // 计算新尺寸（限制最小/最大范围）
  const newWidth = startWidth.value + (e.clientX - startX.value);
  const newHeight = startHeight.value + (e.clientY - startY.value);
  width.value = Math.max(minWidth, Math.min(maxWidth, newWidth));
  height.value = Math.max(minHeight, Math.min(maxHeight, newHeight));
};

const handleResizeEnd = () => {
  isResizing.value = false;
};

// ========== 工具函数（原有） ==========
const showMessage = (type, content) => {
  try {
    const app = document.querySelector('#app')?.__vue_app__;
    if (app?.config?.globalProperties?.$message) {
      app.config.globalProperties.$message[type]({ message: content, duration: 3000 });
    } else {
      alert(`${type.toUpperCase()}: ${content}`);
    }
  } catch (e) {
    alert(content);
  }
};

const scrollToBottom = () => {
  nextTick(() => {
    setTimeout(() => {
      if (chatHistoryRef.value) {
        chatHistoryRef.value.scrollTop = chatHistoryRef.value.scrollHeight;
      }
    }, 100);
  });
};

// ========== 关闭/收起按钮逻辑（原有） ==========
const handleClose = () => {
  // 停止语音
  handleStopSpeak();
  // 仅收起面板，不跳转路由（全局悬浮窗无需跳转）
  isPanelOpen.value = false;
};

// ========== 业务逻辑（改造：新增语音合成） ==========
const sendQuickQuestion = (question) => {
  inputValue.value = question;
  sendMessage();
};

const sendMessage = async () => {
  const question = inputValue.value.trim();
  if (!question) {
    showMessage('warning', '请输入有效问题！');
    return;
  }

  // 添加用户消息
  messageList.value.push({ role: 'user', content: question });
  inputValue.value = '';
  loading.value = true;
  scrollToBottom();

  try {
    // 调用Django后端ChatBotView接口
    const res = await api.post('/api/chatbot/', { question });
    // 适配后端返回格式：{code:200, answer:"xxx"}
    let answer = '';
    if (res.data.code === 200 && res.data.answer) {
      answer = res.data.answer;
    } else {
      throw new Error('接口返回格式错误');
    }

    // 调用ChatTTS合成语音
    const voiceUrl = await getBackendVoice(answer);

    // 添加机器人消息（包含语音URL）
    messageList.value.push({
      role: 'bot',
      content: answer,
      voiceUrl: voiceUrl
    });

    // 自动播放语音（优先后端）
    if (voiceUrl) {
      await playBackendVoice(voiceUrl, messageList.value.length - 1);
    } else {
      // 降级为原生播报
      speakText(answer);
    }
  } catch (err) {
    // 接口失败时，使用本地模拟数据
    console.warn('接口请求失败，使用本地模拟数据:', err);
    const answer = mockAnswers[question] || '抱歉，我暂时无法回答您的问题，我们会不断完善知识库~';

    // 调用ChatTTS合成语音
    const voiceUrl = await getBackendVoice(answer);

    // 添加机器人消息
    messageList.value.push({
      role: 'bot',
      content: answer,
      voiceUrl: voiceUrl
    });

    // 自动播放语音
    if (voiceUrl) {
      await playBackendVoice(voiceUrl, messageList.value.length - 1);
    } else {
      speakText(answer);
    }
  } finally {
    loading.value = false;
    scrollToBottom();
  }
};

// ========== 生命周期（改造：清理音频实例） ==========
onMounted(() => {
  // 监听拖拽事件（全局）
  window.addEventListener('mousemove', handleMouseMove);
  window.addEventListener('mouseup', handleMouseUp);
  // 监听缩放事件（全局）
  window.addEventListener('mousemove', handleResizeMove);
  window.addEventListener('mouseup', handleResizeEnd);
  // 移动端兼容
  window.addEventListener('touchmove', (e) => handleMouseMove(e.touches[0]), { passive: false });
  window.addEventListener('touchend', handleMouseUp);

  // 检查语音支持
  isSpeechSupported = !!window.speechSynthesis;
});

onBeforeUnmount(() => {
  // 移除全局监听
  window.removeEventListener('mousemove', handleMouseMove);
  window.removeEventListener('mouseup', handleMouseUp);
  window.removeEventListener('mousemove', handleResizeMove);
  window.removeEventListener('mouseup', handleResizeEnd);
  window.removeEventListener('touchmove', handleMouseMove);
  window.removeEventListener('touchend', handleMouseUp);

  // 停止所有语音
  handleStopSpeak();

  // 清理音频实例
  audioInstances.value = {};
});
</script>

<style scoped>
/* ========== 原有样式（保留） ========== */
.chatbot-float-container {
  position: fixed;
  z-index: 9999; /* 确保在最顶层 */
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.chatbot-float-btn {
  width: 70px;
  height: 70px;
  border-radius: 50%;
  background-color: #409eff;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  cursor: move; /* 拖拽光标 */
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.3);
  transition: all 0.2s ease;
  padding: 8px;
}

.chatbot-float-btn:hover {
  background-color: #337ecc;
  transform: scale(1.05);
}

.float-btn-text {
  font-size: 12px;
  color: white;
  margin-top: 4px;
  white-space: nowrap;
}

.chatbot-container {
  border: 1px solid #e6e6e6;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  font-family: "Microsoft YaHei", sans-serif;
  background-color: white;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
  animation: fadeIn 0.2s ease;
  position: relative; /* 为缩放手柄提供定位 */
}

.resize-handle {
  position: absolute;
  right: 0;
  bottom: 0;
  width: 16px;
  height: 16px;
  background: linear-gradient(135deg, transparent 0%, transparent 50%, #409eff 50%, #409eff 100%);
  cursor: nwse-resize;
  border-bottom-right-radius: 8px;
}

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

.chatbot-header {
  padding: 12px 20px;
  background-color: #409eff;
  color: white;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-actions {
  display: flex;
  gap: 8px;
}

.minimize-btn {
  padding: 4px 12px;
  background-color: #f0f9ff;
  color: #409eff;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 14px;
}

.minimize-btn:hover {
  background-color: #e0f2fe;
}

.stop-speak-btn {
  padding: 4px 12px;
  background-color: white;
  color: #409eff;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 14px;
}

.stop-speak-btn:hover {
  background-color: #f0f9ff;
}

.close-btn {
  padding: 4px 12px;
  background-color: #ff4d4f;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 14px;
}

.close-btn:hover {
  background-color: #ff7875;
}

.chat-history {
  flex: 1;
  padding: 15px;
  overflow-y: auto;
  background-color: #f9f9f9;
  scrollbar-width: thin;
  scrollbar-color: #409eff #f9f9f9;
}

.chat-history::-webkit-scrollbar {
  width: 6px;
}
.chat-history::-webkit-scrollbar-track {
  background: #f9f9f9;
}
.chat-history::-webkit-scrollbar-thumb {
  background-color: #409eff;
  border-radius: 6px;
}

.chat-item {
  display: flex;
  margin-bottom: 12px;
  max-width: 90%; /* 适配窄面板 */
}

.chat-item.user {
  flex-direction: row-reverse;
  margin-left: auto;
}

.chat-item.bot {
  flex-direction: row;
  margin-right: auto;
}

.avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background-color: #e6e6e6;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 16px;
  flex-shrink: 0;
}

.chat-item.user .avatar {
  background-color: #409eff;
  color: white;
  margin-left: 8px;
}

.chat-item.bot .avatar {
  margin-right: 8px;
}

.content {
  padding: 8px 12px;
  border-radius: 16px;
  background-color: white;
  box-shadow: 0 1px 2px rgba(0,0,0,0.1);
  line-height: 1.5;
  font-size: 13px;
  word-wrap: break-word;
  position: relative;
}

.chat-item.user .content {
  background-color: #409eff;
  color: white;
}

.quick-questions {
  padding: 8px 15px;
  border-top: 1px solid #e6e6e6;
  border-bottom: 1px solid #e6e6e6;
  background-color: white;
}

.quick-btn {
  display: inline-block;
  padding: 3px 8px;
  margin: 0 4px 4px 0;
  background-color: #f0f9ff;
  color: #409eff;
  border-radius: 4px;
  font-size: 12px;
  cursor: pointer;
  transition: background-color 0.2s;
}

.quick-btn:hover {
  background-color: #e0f2fe;
}

.chat-input {
  padding: 10px 15px;
  display: flex;
  gap: 8px;
  background-color: white;
}

.input-box {
  flex: 1;
  padding: 8px 10px;
  border: 1px solid #e6e6e6;
  border-radius: 4px;
  outline: none;
  font-size: 13px;
  transition: border-color 0.2s;
}

.input-box:focus {
  border-color: #409eff;
  box-shadow: 0 0 0 2px rgba(64, 158, 255, 0.1);
}

.send-btn {
  padding: 8px 15px;
  background-color: #409eff;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 13px;
  transition: background-color 0.2s;
}

.send-btn:disabled {
  background-color: #93c5fd;
  cursor: not-allowed;
  opacity: 0.8;
}

.send-btn:hover:not(:disabled) {
  background-color: #337ecc;
}

/* ========== 新增：语音播放按钮样式 ========== */
.voice-play-btn {
  display: inline-block;
  margin-top: 6px;
  padding: 2px 8px;
  background-color: #f0f9ff;
  color: #409eff;
  border: none;
  border-radius: 4px;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.voice-play-btn:hover {
  background-color: #e0f2fe;
}

.voice-play-btn.playing {
  background-color: #409eff;
  color: white;
}
</style>