/**
 * 前端文字转语音播报工具（兼容全局ElMessage + 多浏览器）
 * @param {string} text - 要播报的文字
 * @param {boolean} stopPre - 是否停止当前正在播放的语音（默认true）
 * @returns {boolean} - 是否播报成功
 */
export const speakText = (text, stopPre = true) => {
  // 空文本直接返回，避免无效调用
  if (!text || typeof text !== 'string') {
    console.warn('语音播报失败：文本为空或格式错误');
    return false;
  }

  // 兼容检查：浏览器不支持SpeechSynthesis API
  if (!window.speechSynthesis) {
    // 优先用全局ElMessage（main.js已注册），降级到原生alert
    try {
      const app = document.querySelector('#app')?.__vue_app__;
      if (app && app.config.globalProperties.$message) {
        app.config.globalProperties.$message.warning({
          message: '您的浏览器不支持语音播报（建议使用Chrome/Edge）',
          duration: 3000,
          showClose: true,
          center: true
        });
      } else {
        alert('您的浏览器不支持语音播报（建议使用Chrome/Edge）');
      }
    } catch (e) {
      alert('您的浏览器不支持语音播报（建议使用Chrome/Edge）');
    }
    return false;
  }

  // 停止之前的语音播放（避免多语音叠加）
  if (stopPre && window.speechSynthesis.speaking) {
    window.speechSynthesis.cancel();
  }

  // 创建语音实例并配置参数
  const utterance = new SpeechSynthesisUtterance(text.trim());

  // 兼容不同浏览器的中文语言标识
  utterance.lang = 'zh-CN' || 'zh-Hans' || 'zh';
  utterance.volume = 1;           // 音量（0-1，1为最大）
  utterance.rate = 1;             // 语速（0.1-10，1为正常）
  utterance.pitch = 1;            // 音调（0-2，1为正常）

  // 播放失败兜底提示
  utterance.onerror = (err) => {
    console.error('语音播报失败：', err);
    try {
      const app = document.querySelector('#app')?.__vue_app__;
      if (app && app.config.globalProperties.$message) {
        app.config.globalProperties.$message.error({
          message: '语音播报失败，请重试',
          duration: 3000,
          showClose: true
        });
      }
    } catch (e) {
      alert('语音播报失败，请重试');
    }
  };

  // 执行播放
  window.speechSynthesis.speak(utterance);
  return true;
};

/**
 * 停止所有正在播放的语音（原生SpeechSynthesis）
 */
export const stopSpeak = () => {
  if (window.speechSynthesis && window.speechSynthesis.speaking) {
    window.speechSynthesis.cancel();
  }
};

// ---------------- 新增：后端ChatTTS语音合成相关 ----------------
/**
 * 调用后端ChatTTS接口合成语音（返回可播放的音频URL）
 * @param {string} text - 要合成的文本
 * @returns {Promise<{code: number, voice_url: string, error: string}>}
 */
export const textToSpeech = async (text) => {
  if (!text || typeof text !== 'string') {
    return { code: 500, voice_url: '', error: '文本为空或格式错误' };
  }

  try {
    // 后端ChatTTS服务地址（FastAPI运行的地址）
    const response = await fetch('http://localhost:8001/text_to_voice', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ text: text.trim() })
    });

    const result = await response.json();
    return result;
  } catch (error) {
    console.error('调用后端语音合成接口失败：', error);
    return {
      code: 500,
      voice_url: '',
      error: `接口调用失败：${error.message}`
    };
  }
};

/**
 * 播放后端合成的语音音频
 * @param {string} voiceUrl - 后端返回的语音URL
 * @param {HTMLAudioElement} audioRef - 音频DOM元素的ref（用于控制播放）
 * @returns {Promise<boolean>}
 */
export const playBackendVoice = async (voiceUrl, audioRef) => {
  if (!voiceUrl) {
    console.warn('播放失败：语音URL为空');
    return false;
  }

  try {
    // 如果传入了audioRef，复用该元素播放
    if (audioRef && audioRef instanceof HTMLAudioElement) {
      audioRef.src = voiceUrl;
      await audioRef.play();
    } else {
      // 否则创建临时音频元素播放
      const audio = new Audio(voiceUrl);
      await audio.play();
    }
    return true;
  } catch (error) {
    console.error('播放后端语音失败：', error);
    // 降级使用原生播报
    try {
      const app = document.querySelector('#app')?.__vue_app__;
      if (app && app.config.globalProperties.$message) {
        app.config.globalProperties.$message.warning({
          message: '音频播放失败，已切换为浏览器原生语音播报',
          duration: 3000,
          showClose: true
        });
      }
    } catch (e) {}
    return false;
  }
};