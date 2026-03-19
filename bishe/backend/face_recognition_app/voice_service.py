# face_recognition_app/voice_service.py —— 整合到Django的语音服务
import os
import uuid
import subprocess
import numpy as np
import wave
from django.conf import settings

# 屏蔽无关警告
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
import warnings
warnings.filterwarnings("ignore")

# ====================== 配置项（适配Django） ======================
# 音频路径：基于Django的BASE_DIR
BASE_DIR = settings.BASE_DIR
VOICE1 = os.path.join(BASE_DIR, "voice_train/my_voice1.m4a")
VOICE2 = os.path.join(BASE_DIR, "voice_train/my_voice2.m4a")
VOICE_SAVE_DIR = os.path.join(BASE_DIR, "voice_output")
TEMP_WAV_DIR = os.path.join(BASE_DIR, "voice_train/temp_wav")
FFMPEG_PATH = "D:/ffmpeg-8.0.1-essentials_build/bin/ffmpeg.exe"

# 创建必要目录
for dir_path in [VOICE_SAVE_DIR, TEMP_WAV_DIR]:
    if not os.path.exists(dir_path):
        os.makedirs(dir_path, exist_ok=True)

# ====================== 全局加载ChatTTS和音色（启动Django时加载一次） ======================
chat_tts = None
custom_voice_emb = None

def init_chattts():
    """初始化ChatTTS（全局只加载一次）"""
    global chat_tts, custom_voice_emb
    if chat_tts is not None:
        return chat_tts, custom_voice_emb

    try:
        import ChatTTS
        # 初始化ChatTTS
        chat = ChatTTS.Chat()
        try:
            chat.load_models()
        except AttributeError:
            try:
                chat.load()
            except:
                pass
        print("✅ ChatTTS模型加载成功")

        # M4A转WAV
        def m4a_to_wav(m4a_path, wav_path):
            cmd = [
                FFMPEG_PATH,
                "-i", m4a_path,
                "-ar", "24000",
                "-ac", "1",
                "-sample_fmt", "s16",
                "-codec:a", "pcm_s16le",
                "-y",
                wav_path
            ]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
            return True

        # 转换两段音频
        voice1_wav = os.path.join(TEMP_WAV_DIR, "voice1_temp.wav")
        voice2_wav = os.path.join(TEMP_WAV_DIR, "voice2_temp.wav")
        m4a_to_wav(VOICE1, voice1_wav)
        m4a_to_wav(VOICE2, voice2_wav)
        print("✅ 两段M4A音频转换完成")

        # 读取WAV（内置wave库）
        def read_wav_file(wav_path):
            with wave.open(wav_path, 'rb') as wf:
                nchannels, sampwidth, framerate, nframes = wf.getparams()[:4]
                raw_data = wf.readframes(nframes)
                data = np.frombuffer(raw_data, dtype=np.int16)
                data = data / 32768.0
                if nchannels > 1:
                    data = data.reshape(-1, nchannels).mean(axis=1)
                return data, framerate

        wav1, _ = read_wav_file(voice1_wav)
        wav2, _ = read_wav_file(voice2_wav)

        # 提取音色（兼容版本）
        try:
            emb1 = chat.get_voice_embedding(wav1)
            emb2 = chat.get_voice_embedding(wav2)
            custom_voice_emb = 0.5 * emb1 + 0.5 * emb2
            print("✅ 定制音色加载成功")
        except AttributeError:
            custom_voice_emb = None
            print("⚠️ ChatTTS版本不支持定制音色，使用默认音色")

        chat_tts = chat
        return chat, custom_voice_emb
    except Exception as e:
        print(f"❌ ChatTTS初始化失败：{str(e)}")
        return None, None

# 启动时初始化
init_chattts()

# ====================== 核心：语音合成函数 ======================
def text_to_voice(text: str):
    """文本转语音（Django视图调用）"""
    if not text or not text.strip():
        return "", "fail", "文本为空"

    try:
        chat, emb = init_chattts()
        if chat is None:
            return "", "fail", "ChatTTS未初始化"

        text_clean = text.strip()
        # 合成语音
        if emb is not None:
            wavs = chat.infer([text_clean], stream=False, params={"voice_emb": emb, "speed": 1.0})
        else:
            wavs = chat.infer([text_clean], stream=False, params={"speed": 1.0})

        # 保存WAV文件
        fname = f"voice_{uuid.uuid4().hex[:8]}.wav"
        fpath = os.path.join(VOICE_SAVE_DIR, fname)
        wav_data = np.array(wavs[0])
        wav_data = (wav_data * 32767).astype(np.int16)
        with wave.open(fpath, 'wb') as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(wav_data.tobytes())

        # 返回可访问的URL（适配Django静态文件）
        voice_url = f"/voice_output/{fname}"
        return voice_url, "success", ""
    except Exception as e:
        return "", "fail", str(e)