from __future__ import annotations

from typing import Optional, Tuple, List
import io
import pyttsx3  # 语音播报核心库
import numpy as np
import torch
from PIL import Image
from django.conf import settings
from django.contrib.auth import get_user_model
from torchvision import transforms

from .models import FaceSample

User = get_user_model()

# ==================== 人脸识别模型相关 ====================
_model: Optional[torch.nn.Module] = None
_device: Optional[torch.device] = None

def _load_model() -> torch.nn.Module:
    """
    加载训练好的 ArcFace CNN 模型（只在第一次调用时加载一次）。
    """
    global _model, _device
    if _model is not None:
        return _model

    model_path = getattr(settings, "FACE_MODEL_PATH", None)
    if not model_path:
        raise RuntimeError("未在 settings 中配置 FACE_MODEL_PATH。")

    _device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    # 加载模型（假设保存的是整个模型）
    _model = torch.load(model_path, map_location=_device)
    _model.eval()
    return _model

# 图片预处理管道
_preprocess = transforms.Compose(
    [
        transforms.Resize((112, 112)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5]),
    ]
)

def _image_to_tensor(image_file) -> torch.Tensor:
    """将 Django 上传的图片转换为模型输入张量"""
    if hasattr(image_file, "read"):
        image_file.seek(0)
        img_bytes = image_file.read()
        image = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    else:
        image = Image.open(image_file).convert("RGB")

    tensor = _preprocess(image).unsqueeze(0)  # [1, C, H, W]
    return tensor

def extract_embedding_from_image(image_file) -> List[float]:
    """从图片中提取人脸特征向量"""
    model = _load_model()
    tensor = _image_to_tensor(image_file)

    device = _device if _device else torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tensor = tensor.to(device)

    with torch.no_grad():
        embedding = model(tensor)

    # 兼容模型多输出情况
    if isinstance(embedding, (list, tuple)):
        embedding = embedding[0]

    embedding = embedding.squeeze().cpu().numpy().astype(float)
    # L2 归一化
    norm = np.linalg.norm(embedding)
    if norm > 0:
        embedding = embedding / norm

    return embedding.tolist()

def recognize_face_from_embedding(embedding: List[float]) -> Tuple[Optional[User], Optional[float]]:
    """根据特征向量匹配数据库中的人脸"""
    if not embedding:
        return None, None

    query = np.array(embedding, dtype=float)
    norm = np.linalg.norm(query)
    if norm == 0:
        return None, None
    query = query / norm

    samples = FaceSample.objects.select_related("user").exclude(embedding__isnull=True)
    if not samples.exists():
        return None, None

    best_user: Optional[User] = None
    best_sim: float = -1.0

    for sample in samples:
        emb = sample.embedding
        if not emb:
            continue
        db_vec = np.array(emb, dtype=float)
        db_norm = np.linalg.norm(db_vec)
        if db_norm == 0:
            continue
        db_vec = db_vec / db_norm
        sim = float(np.dot(query, db_vec))
        if sim > best_sim:
            best_sim = sim
            best_user = sample.user

    # 相似度阈值
    threshold = 0.5
    if best_user is None or best_sim < threshold:
        return None, None

    return best_user, best_sim

# ==================== 语音播报相关（核心修复） ====================
# 全局语音引擎单例
_tts_engine: Optional[pyttsx3.Engine] = None

def _get_tts_engine() -> pyttsx3.Engine:
    """获取语音合成引擎（单例模式，避免重复初始化）"""
    global _tts_engine
    if _tts_engine is None:
        try:
            _tts_engine = pyttsx3.init()
            # 配置语音参数
            _tts_engine.setProperty('rate', 150)    # 语速：150字/分钟
            _tts_engine.setProperty('volume', 1.0)  # 音量：最大
            # 可选：切换中文发音人（Windows系统）
            # voices = _tts_engine.getProperty('voices')
            # for voice in voices:
            #     if 'Chinese' in voice.name or '中文' in voice.name:
            #         _tts_engine.setProperty('voice', voice.id)
            #         break
        except Exception as e:
            print(f"初始化语音引擎失败: {e}")
            raise  # 抛出错误，方便排查
    return _tts_engine

def speak(text: str, block: bool = True) -> None:
    """
    文字转语音播放
    :param text: 要播报的文字
    :param block: 是否阻塞（True=等播报完再返回，False=异步播报）
    """
    try:
        engine = _get_tts_engine()
        engine.say(text)
        if block:
            engine.runAndWait()  # 阻塞直到播报完成
        else:
            engine.startLoop(False)
            engine.iterate()
            engine.endLoop()
    except Exception as e:
        print(f"语音播报失败: {e}")
