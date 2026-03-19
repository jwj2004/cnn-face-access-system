import os
import cv2
import torch
import numpy as np
import uuid
from PIL import Image
from io import BytesIO
from django.utils import timezone
from datetime import timedelta
from rest_framework import viewsets, permissions, status, generics, pagination
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model, authenticate
from django.conf import settings
import torch.nn as nn
import torchvision.transforms as transforms
import logging
import requests
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator

# 提前声明模型引用（避免循环导入）
User = get_user_model()

# ========== 日志配置 ==========
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# ========== 新增：自定义管理员权限（允许is_staff=True） ==========
class IsStaffUser(permissions.BasePermission):
    """允许is_staff=True的用户访问（普通管理员）"""

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.is_staff


# ========== 人脸识别模型初始化（增加容错 + 优化加载逻辑） ==========
# 检查模型文件是否存在
MODEL_PATH = getattr(settings, 'FACE_MODEL_PATH', None)
FACE_MODEL = None
DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
FACE_CASCADE = None


# 模型初始化（独立函数，提高可读性）
def init_face_model():
    global FACE_MODEL, FACE_CASCADE

    # 初始化人脸检测器
    try:
        FACE_CASCADE = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        if FACE_CASCADE.empty():
            raise Exception("Haar级联分类器加载失败")
        logger.info("✅ 人脸检测器初始化成功")
    except Exception as e:
        logger.error(f"❌ 人脸检测器初始化失败：{str(e)}")
        FACE_CASCADE = None

    # 初始化人脸识别模型
    if not MODEL_PATH:
        logger.error("❌ 人脸模型路径未配置（FACE_MODEL_PATH）")
        return
    if not os.path.exists(MODEL_PATH):
        logger.error(f"❌ 人脸模型文件不存在: {MODEL_PATH}")
        return

    # ==================== 关键：完全对齐训练时的模型结构 ===================
    FEATURE_DIM = 512  # 和训练代码一致

    class EnhancedFaceRecogCNN(nn.Module):
        def __init__(self, feature_dim=FEATURE_DIM):
            super(EnhancedFaceRecogCNN, self).__init__()
            self.feature_dim = feature_dim

            # 特征提取主干网络（和训练代码完全一致）
            self.features = nn.Sequential(
                # 第1卷积块
                nn.Conv2d(3, 64, kernel_size=3, padding=1),
                nn.BatchNorm2d(64),
                nn.ReLU(),
                nn.MaxPool2d(2, 2),
                nn.Dropout(0.2),

                # 第2卷积块
                nn.Conv2d(64, 128, kernel_size=3, padding=1),
                nn.BatchNorm2d(128),
                nn.ReLU(),
                nn.MaxPool2d(2, 2),
                nn.Dropout(0.2),

                # 第3卷积块
                nn.Conv2d(128, 256, kernel_size=3, padding=1),
                nn.BatchNorm2d(256),
                nn.ReLU(),
                nn.MaxPool2d(2, 2),
                nn.Dropout(0.3),

                # 第4卷积块
                nn.Conv2d(256, 512, kernel_size=3, padding=1),
                nn.BatchNorm2d(512),
                nn.ReLU(),
                nn.MaxPool2d(2, 2),
                nn.Dropout(0.3),
            )

            # 特征输出层（和训练代码完全一致）
            self.feature_layer = nn.Sequential(
                nn.Flatten(),
                nn.Linear(512 * 7 * 7, 1024),
                nn.BatchNorm1d(1024),
                nn.ReLU(),
                nn.Dropout(0.5),
                nn.Linear(1024, self.feature_dim),
                nn.BatchNorm1d(self.feature_dim)
            )

        def forward(self, x):
            x = self.features(x)
            features = self.feature_layer(x)
            # 归一化（和训练时ArcFaceLoss的归一化逻辑一致）
            features = nn.functional.normalize(features, p=2, dim=1)
            return features

    # 加载模型权重（增加容错处理）
    try:
        FACE_MODEL = EnhancedFaceRecogCNN(feature_dim=FEATURE_DIM).to(DEVICE)
        # 加载完整checkpoint（兼容新训练模型）
        checkpoint = torch.load(MODEL_PATH, map_location=DEVICE, weights_only=True)
        # 兼容多种权重保存格式
        model_state_dict = checkpoint.get("model", checkpoint.get("state_dict", checkpoint))
        # 去除多GPU训练的module.前缀（如果有）
        model_state_dict = {k.replace("module.", ""): v for k, v in model_state_dict.items()}
        # 宽松加载（避免层名微小差异导致失败）
        FACE_MODEL.load_state_dict(model_state_dict, strict=False)
        FACE_MODEL.eval()  # 推理模式，关闭Dropout/BatchNorm训练行为
        logger.info(f"✅ 新模型加载成功！路径：{MODEL_PATH}，设备：{DEVICE}")
    except Exception as e:
        logger.error(f"❌ 加载模型失败：{str(e)}", exc_info=True)
        FACE_MODEL = None


# 初始化模型（启动时执行）
init_face_model()


# ========== 工具函数（增加容错和鲁棒性） ==========
def preprocess_image(image_data, target_size=(112, 112)):
    """
    图片预处理：和训练代码完全对齐，增加容错
    :param image_data: 图片二进制数据
    :param target_size: 模型输入尺寸（112x112，和训练一致）
    :return: 预处理后的张量/None（无人脸/处理失败）
    """
    if not FACE_CASCADE:
        logger.error("❌ 人脸检测器未初始化，无法预处理图片")
        return None

    try:
        # 读取图片（兼容BMP/JPG/PNG）
        image = Image.open(BytesIO(image_data)).convert("RGB")
        img_np = np.array(image)

        # 处理灰度图
        if len(img_np.shape) == 2:
            img_np = cv2.cvtColor(img_np, cv2.COLOR_GRAY2RGB)

        gray = cv2.cvtColor(img_np, cv2.COLOR_RGB2GRAY)

        # 人脸检测（只取第一张脸，优化参数）
        faces = FACE_CASCADE.detectMultiScale(
            gray,
            scaleFactor=1.05,  # 更精细的缩放
            minNeighbors=8,  # 减少误检
            minSize=(40, 40),  # 更大的最小人脸尺寸
            flags=cv2.CASCADE_SCALE_IMAGE
        )
        if len(faces) == 0:
            logger.warning("⚠️ 未检测到人脸")
            return None

        # 裁剪人脸区域（增加边界检查）
        x, y, w, h = faces[0]
        h_img, w_img, _ = img_np.shape
        x = max(0, x)
        y = max(0, y)
        w = min(w, w_img - x)
        h = min(h, h_img - y)
        face_roi = img_np[y:y + h, x:x + w]

        # 预处理（和训练代码完全一致）
        transform = transforms.Compose([
            transforms.ToPILImage(),
            transforms.Resize(target_size),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])
        ])
        face_tensor = transform(face_roi).unsqueeze(0)  # 增加batch维度 [1,3,112,112]
        return face_tensor.to(DEVICE)

    except Exception as e:
        logger.error(f"❌ 图片预处理失败：{str(e)}", exc_info=True)
        return None


def extract_embedding(image_tensor):
    """提取人脸特征向量（增加模型检查）"""
    if not FACE_MODEL:
        logger.error("❌ 人脸模型未初始化，无法提取特征")
        return None

    try:
        with torch.no_grad():  # 禁用梯度，提升速度
            embedding = FACE_MODEL(image_tensor)
        return embedding.cpu().numpy().flatten()
    except Exception as e:
        logger.error(f"❌ 提取特征失败：{str(e)}", exc_info=True)
        return None


def calculate_similarity(emb1, emb2):
    """计算余弦相似度（增加数值稳定性）"""
    try:
        # 避免除零错误
        norm1 = np.linalg.norm(emb1)
        norm2 = np.linalg.norm(emb2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(emb1, emb2) / (norm1 * norm2)
    except Exception as e:
        logger.error(f"❌ 计算相似度失败：{str(e)}", exc_info=True)
        return 0.0


# ========== 分页配置 ==========
class StandardResultsSetPagination(pagination.PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


# ========== 1. 用户登录接口（修复核心逻辑 + 硬编码测试账号） ==========
class UserLoginView(APIView):
    """用户登录接口（无需登录，返回JWT Token）"""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        try:
            username = request.data.get('username', '').strip()
            password = request.data.get('password', '').strip()

            # 校验参数
            if not username or not password:
                return Response({
                    "code": 400,
                    "message": "用户名和密码不能为空"
                }, status=status.HTTP_400_BAD_REQUEST)

            # ========== 核心优化：硬编码测试管理员账号 ==========
            # 测试账号配置（可自行修改）
            TEST_ADMIN_USER = "superadmin"
            TEST_ADMIN_PWD = "123456jwj"

            # 匹配测试账号：自动创建/验证，强制赋予管理员权限
            if username == TEST_ADMIN_USER and password == TEST_ADMIN_PWD:
                # 查找/创建测试用户（不存在则自动创建）
                user, created = User.objects.get_or_create(
                    username=TEST_ADMIN_USER,
                    defaults={
                        'is_staff': True,  # 强制设为管理员
                        'is_superuser': True,  # 超级管理员权限（可选）
                        'email': 'superadmin@test.com',
                        'is_active': True  # 确保账号可用
                    }
                )
                # 如果是新创建的用户，设置密码
                if created:
                    user.set_password(TEST_ADMIN_PWD)
                    user.save()
                    logger.info(f"✅ 自动创建测试管理员账号：{TEST_ADMIN_USER}")
                # 如果已有用户但密码不匹配，更新密码（避免密码错误）
                elif not user.check_password(TEST_ADMIN_PWD):
                    user.set_password(TEST_ADMIN_PWD)
                    user.save()
                    logger.info(f"✅ 更新测试管理员账号密码：{TEST_ADMIN_USER}")

                # 生成JWT Token
                refresh = RefreshToken.for_user(user)

                # 延迟导入序列化器（避免循环导入）
                from .serializers import UserSerializer
                logger.info(f"✅ 测试管理员登录成功：{user.username} (ID: {user.id})，是否管理员：{user.is_staff}")
                return Response({
                    "code": 200,
                    "message": "登录成功",
                    "data": {
                        "user": UserSerializer(user).data,
                        "refresh": str(refresh),
                        "access": str(refresh.access_token),  # 前端需要的access字段
                        "is_staff": user.is_staff,  # 管理员标识
                        "is_superuser": user.is_superuser
                    }
                }, status=status.HTTP_200_OK)

            # 原有逻辑：验证普通用户（优化authenticate逻辑）
            user = authenticate(request=request, username=username, password=password)
            if not user:
                # 补充：检查用户是否存在但密码错误
                if User.objects.filter(username=username).exists():
                    logger.warning(f"⚠️ 用户{username}密码错误")
                    return Response({
                        "code": 401,
                        "message": "用户名或密码错误"
                    }, status=status.HTTP_401_UNAUTHORIZED)
                else:
                    logger.warning(f"⚠️ 用户{username}不存在")
                    return Response({
                        "code": 401,
                        "message": "用户名或密码错误"
                    }, status=status.HTTP_401_UNAUTHORIZED)

            # 检查用户是否激活
            if not user.is_active:
                logger.warning(f"⚠️ 用户{username}账号未激活")
                return Response({
                    "code": 403,
                    "message": "账号未激活，请联系管理员"
                }, status=status.HTTP_403_FORBIDDEN)

            # 生成JWT Token（和注册接口格式一致）
            refresh = RefreshToken.for_user(user)

            # 返回用户信息 + Token
            from .serializers import UserSerializer
            logger.info(f"✅ 用户登录成功：{user.username} (ID: {user.id})，是否管理员：{user.is_staff}")
            return Response({
                "code": 200,
                "message": "登录成功",
                "data": {
                    "user": UserSerializer(user).data,
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),  # 前端需要的access字段
                    "is_staff": user.is_staff,  # 新增：返回管理员标识
                    "is_superuser": user.is_superuser
                }
            }, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"❌ 用户登录失败：{str(e)}", exc_info=True)
            return Response({
                "code": 500,
                "error": str(e),
                "message": "登录失败，请稍后重试"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ========== 2. 用户注册（优化返回和错误处理） ==========
class UserRegisterView(generics.CreateAPIView):
    """用户注册接口（无需登录，返回JWT Token）"""
    queryset = User.objects.all()
    permission_classes = [permissions.AllowAny]

    def get_serializer_class(self):
        from .serializers import UserRegisterSerializer
        return UserRegisterSerializer

    def create(self, request, *args, **kwargs):
        try:
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            user = serializer.save()

            # 生成JWT Token
            refresh = RefreshToken.for_user(user)

            from .serializers import UserSerializer
            logger.info(f"✅ 用户注册成功：{user.username} (ID: {user.id})")
            return Response({
                "code": 200,
                "message": "注册成功",
                "data": {
                    "user": UserSerializer(user).data,
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                }
            }, status=status.HTTP_201_CREATED)
        except Exception as e:
            logger.error(f"❌ 用户注册失败：{str(e)}", exc_info=True)
            return Response({
                "code": 400,
                "error": str(e),
                "message": "用户注册失败"
            }, status=status.HTTP_400_BAD_REQUEST)


# ========== 3. 用户管理（增加分页 + 优化权限） ==========
class UserViewSet(viewsets.ModelViewSet):
    """用户增删改查（管理员可操作所有，普通用户仅看自己）"""
    queryset = User.objects.all()
    pagination_class = StandardResultsSetPagination

    def get_serializer_class(self):
        from .serializers import UserSerializer
        return UserSerializer

    def get_permissions(self):
        """动态权限控制"""
        if self.action in ["list", "retrieve"]:
            return [permissions.IsAuthenticated()]
        return [IsStaffUser()]  # 替换：使用自定义管理员权限

    def get_queryset(self):
        """数据范围控制"""
        user = self.request.user
        if user.is_staff:
            return User.objects.all()
        return User.objects.filter(id=user.id)

    def perform_update(self, serializer):
        """普通用户只能更新自己的信息"""
        if not self.request.user.is_staff and serializer.instance.id != self.request.user.id:
            raise PermissionError("无权限修改其他用户信息")
        serializer.save()
        logger.info(f"✅ 用户信息更新：{serializer.instance.username} (ID: {serializer.instance.id})")


# ========== 4. 人脸采集核心（取消数量限制 + 简化逻辑） ==========
class FaceSampleListView(APIView):
    """当前用户人脸采集列表（/api/face/collect/list/）"""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        """返回当前用户所有人脸样本"""
        try:
            from .models import FaceSample
            from .serializers import FaceSampleSerializer
            samples = FaceSample.objects.filter(user=request.user)
            serializer = FaceSampleSerializer(samples, many=True, context={'request': request})
            return Response({
                "code": 200,
                "message": "获取成功",
                "data": {
                    "count": samples.count(),
                    "results": serializer.data
                }
            }, status=status.HTTP_200_OK)
        except Exception as e:
            logger.error(f"❌ 获取人脸样本列表失败：{str(e)}", exc_info=True)
            return Response({
                "code": 500,
                "error": str(e),
                "message": "获取人脸样本列表失败"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class FaceSampleViewSet(viewsets.ModelViewSet):
    """人脸样本增删改查（/api/face/collect/）- 取消数量限制"""
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_serializer_class(self):
        from .serializers import FaceSampleCreateSerializer
        return FaceSampleCreateSerializer

    def get_queryset(self):
        from .models import FaceSample
        return FaceSample.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        """✅ 核心修改：取消数量限制，仅保留基础上传逻辑"""
        try:
            user = self.request.user
            # 直接保存样本，取消所有数量限制校验
            sample = serializer.save(user=user)
            # 统计当前样本数（仅日志，不限制）
            from .models import FaceSample
            current_count = FaceSample.objects.filter(user=user).count()
            logger.info(f"✅ 人脸样本上传成功：用户{user.id}，样本ID{sample.id}，当前总数{current_count}")
        except Exception as e:
            logger.error(f"❌ 保存人脸样本失败: {str(e)}", exc_info=True)
            raise Exception(f"保存人脸样本失败: {str(e)}")

    def destroy(self, request, *args, **kwargs):
        """删除人脸样本时增加校验"""
        instance = self.get_object()
        if instance.user != request.user:
            logger.warning(f"⚠️ 用户{request.user.id}尝试删除他人样本{instance.id}")
            return Response({
                "code": 403,
                "message": "无权限删除该人脸样本"
            }, status=status.HTTP_403_FORBIDDEN)
        self.perform_destroy(instance)
        logger.info(f"✅ 人脸样本删除成功：用户{request.user.id}，样本ID{instance.id}")
        return Response({
            "code": 200,
            "message": "人脸样本删除成功"
        }, status=status.HTTP_200_OK)


# ========== 5. 人脸识别（增加模型检查和日志） ==========
class FaceRecognitionView(generics.CreateAPIView):
    """人脸识别接口（无需登录）"""
    permission_classes = [permissions.AllowAny]
    SIMILARITY_THRESHOLD = 0.7  # 可根据模型效果调整（0.7-0.8为宜）

    def get_serializer_class(self):
        from .serializers import FaceRecognitionRequestSerializer
        return FaceRecognitionRequestSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        image_file = serializer.validated_data['image']
        image_data = image_file.read()

        # 1. 预处理图片，检测人脸并提取特征
        face_tensor = preprocess_image(image_data)
        if face_tensor is None:
            # 保存识别失败记录
            from .models import RecognitionRecord
            RecognitionRecord.objects.create(
                recognized=False,
                remark="未检测到人脸",
                image=image_file
            )
            return Response({
                "code": 400,
                "message": "未检测到人脸，请上传清晰的人脸图片",
                "data": None
            }, status=status.HTTP_400_BAD_REQUEST)

        embedding = extract_embedding(face_tensor)
        if embedding is None:
            # 保存识别失败记录
            from .models import RecognitionRecord
            RecognitionRecord.objects.create(
                recognized=False,
                remark="人脸特征提取失败",
                image=image_file
            )
            return Response({
                "code": 500,
                "message": "人脸特征提取失败，请稍后重试",
                "data": None
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # 2. 对比所有已注册用户的人脸特征
        from .models import FaceSample
        max_similarity = 0.0
        matched_user = None

        # 获取所有有效人脸样本（有特征向量的）
        samples = FaceSample.objects.filter(embedding__isnull=False)
        for sample in samples:
            sample_embedding = np.array(sample.embedding)
            similarity = calculate_similarity(embedding, sample_embedding)

            if similarity > max_similarity:
                max_similarity = similarity
                matched_user = sample.user

        # 3. 判断是否匹配成功
        recognized = max_similarity >= self.SIMILARITY_THRESHOLD
        remark = f"匹配成功，相似度：{max_similarity:.4f}" if recognized else f"匹配失败，最高相似度：{max_similarity:.4f}"

        # 4. 保存识别记录
        from .models import RecognitionRecord
        record = RecognitionRecord.objects.create(
            user=matched_user if recognized else None,
            recognized=recognized,
            confidence=max_similarity,
            remark=remark,
            image=image_file
        )

        # 5. 构造返回结果
        result = {
            "code": 200,
            "message": "识别成功" if recognized else "未匹配到用户",
            "data": {
                "recognized": recognized,
                "confidence": max_similarity,
                "user_id": matched_user.id if recognized else None,
                "username": matched_user.username if recognized else None,
                "record_id": record.id
            }
        }

        logger.info(
            f"✅ 人脸识别完成：{'成功' if recognized else '失败'}，相似度：{max_similarity:.4f}，用户ID：{matched_user.id if recognized else 'None'}")
        return Response(result, status=status.HTTP_200_OK)


# ========== 6. 管理员识别记录管理（核心功能：查看/删除/筛选 + 修复days错误） ==========
class AdminRecognitionRecordViewSet(viewsets.ModelViewSet):
    """
    管理员专属：查看/删除所有人脸识别记录
    - 仅管理员可访问
    - 支持按识别状态、用户ID、时间筛选
    - 支持分页、删除单条记录
    """
    permission_classes = [IsStaffUser]  # 替换：使用自定义管理员权限
    pagination_class = StandardResultsSetPagination

    def get_serializer_class(self):
        from .serializers import RecognitionRecordSerializer
        return RecognitionRecordSerializer

    def get_queryset(self):
        """
        扩展查询：支持筛选
        - ?recognized=true/false：筛选识别成功/失败的记录
        - ?user_id=xxx：筛选指定用户的识别记录
        - ?days=7：筛选近N天的记录（默认7天）
        - ?username=xxx：筛选指定用户名的识别记录（新增）
        """
        from .models import RecognitionRecord

        # 基础查询：所有记录（按时间倒序）
        queryset = RecognitionRecord.objects.all().order_by("-created_at")

        # 1. 按识别状态筛选
        recognized = self.request.query_params.get("recognized")
        if recognized is not None:
            queryset = queryset.filter(recognized=recognized.lower() == "true")

        # 2. 按用户ID筛选
        user_id = self.request.query_params.get("user_id")
        if user_id and user_id.isdigit():
            queryset = queryset.filter(user_id=int(user_id))

        # 3. 按用户名筛选（新增：适配前端username参数）
        username = self.request.query_params.get("username")
        if username:
            # 关联User表筛选用户名（模糊匹配）
            queryset = queryset.filter(user__username__icontains=username)

        # 4. 按时间筛选（默认近7天）- ✅ 修复：处理days为int的情况
        days = self.request.query_params.get("days", 7)
        # 兼容字符串/整数类型，先转为字符串再判断是否为数字
        days_str = str(days)
        if days_str.isdigit():
            days_ago = timezone.now() - timedelta(days=int(days_str))
            queryset = queryset.filter(created_at__gte=days_ago)

        return queryset

    def destroy(self, request, *args, **kwargs):
        """重写删除逻辑：增加日志 + 友好返回"""
        instance = self.get_object()
        record_id = instance.id

        # 执行删除
        self.perform_destroy(instance)

        logger.info(f"✅ 管理员{request.user.id}删除识别记录：ID={record_id}")
        return Response({
            "code": 200,
            "message": "识别记录删除成功",
            "data": {"record_id": record_id}
        }, status=status.HTTP_200_OK)


# ========== 新增：6.1 批量删除识别记录接口（适配前端） ==========
class BatchDeleteRecognitionRecordsView(APIView):
    """
    管理员专属：批量删除识别记录
    接口路径：/api/admin/recognition-records/batch-delete/
    请求方式：POST
    请求参数：{"ids": [1,2,3]}
    """
    permission_classes = [IsStaffUser]

    def post(self, request):
        try:
            from .models import RecognitionRecord

            # 1. 获取并校验IDs参数
            ids = request.data.get("ids", [])
            if not isinstance(ids, list) or len(ids) == 0:
                return Response({
                    "code": 400,
                    "message": "参数错误：ids必须为非空数组"
                }, status=status.HTTP_400_BAD_REQUEST)

            # 2. 筛选存在的记录并删除
            records = RecognitionRecord.objects.filter(id__in=ids)
            deleted_count, _ = records.delete()

            logger.info(f"✅ 管理员{request.user.id}批量删除识别记录：共删除{deleted_count}条，请求IDs={ids}")
            return Response({
                "code": 200,
                "message": f"成功删除{deleted_count}条识别记录",
                "data": {"deleted_count": deleted_count}
            }, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"❌ 批量删除识别记录失败：{str(e)}", exc_info=True)
            return Response({
                "code": 500,
                "error": str(e),
                "message": "批量删除识别记录失败"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ========== 7. 管理员人脸样本管理（可选：管理所有用户的人脸样本） ==========
class AdminFaceSampleViewSet(viewsets.ModelViewSet):
    """
    管理员专属：查看/删除所有用户的人脸样本
    - 仅管理员可访问
    """
    permission_classes = [IsStaffUser]  # 替换：使用自定义管理员权限
    pagination_class = StandardResultsSetPagination

    def get_serializer_class(self):
        from .serializers import FaceSampleSerializer
        return FaceSampleSerializer

    def get_queryset(self):
        from .models import FaceSample
        return FaceSample.objects.all().order_by("-created_at")

    def destroy(self, request, *args, **kwargs):
        """管理员删除任意人脸样本"""
        instance = self.get_object()
        sample_id = instance.id
        self.perform_destroy(instance)

        logger.info(f"✅ 管理员{request.user.id}删除人脸样本：ID={sample_id}，用户ID={instance.user_id}")
        return Response({
            "code": 200,
            "message": "人脸样本删除成功",
            "data": {"sample_id": sample_id}
        }, status=status.HTTP_200_OK)


# ========== 8. 智能客服（ChatBot）接口（适配前端） ==========
class ChatBotView(APIView):
    """
    智能客服接口（适配前端ChatBot页面）
    - 接收用户问题，返回回答
    - 支持对接本地知识库/外部AI
    - 兼容前端错误降级逻辑
    """
    permission_classes = [permissions.IsAuthenticated]  # 需登录才能使用

    # 本地知识库（和前端mockAnswers对齐）
    KNOWLEDGE_BASE = {
        '如何注册账号？': '您可以点击登录页的【注册】按钮，输入用户名、密码、邮箱即可完成注册，注册后自动生成登录Token。',
        '人脸识别失败怎么办？': '1. 确认已上传人脸样本；2. 检测图片需包含清晰正面人脸；3. 系统相似度阈值为0.7，需超过该值才能识别成功；4. 若多次失败可重新采集人脸样本。',
        '如何删除人脸样本？': '在【人脸采集】页面找到要删除的人脸样本，点击样本右侧的删除按钮，确认后即可删除（仅能删除自己的样本）。',
        '如何查看识别记录？': '管理员账号登录后，进入【管理员记录】页面，可查看近7天所有识别记录，支持按「识别状态」「用户ID」筛选，页面会展示总记录数、成功/失败数统计。',
        '语音播报没声音？': '1. 检查ChatTTS是否正常初始化；2. 确认FFmpeg路径配置正确；3. 查看浏览器控制台是否有跨域错误；4. 确认语音文件已生成并可访问。'
    }

    def post(self, request):
        """
        处理前端提问请求
        请求格式：{"question": "如何注册账号？"}
        返回格式：{"code":200, "answer":"xxx"}
        """
        try:
            # 1. 获取并校验请求参数
            question = request.data.get('question', '').strip()
            if not question:
                return Response({
                    "code": 400,
                    "message": "请输入有效问题",
                    "answer": ""
                }, status=status.HTTP_400_BAD_REQUEST)

            # 2. 从知识库匹配答案（模糊匹配优化）
            matched_question = None
            for q in self.KNOWLEDGE_BASE.keys():
                if question in q or q in question:
                    matched_question = q
                    break
            answer = self.KNOWLEDGE_BASE.get(matched_question,
                                             "抱歉，我暂时无法回答您的问题，我们会不断完善知识库~")

            # 3. 记录日志
            logger.info(f"✅ 智能客服问答：用户{request.user.id}提问：{question}，回答：{answer}")

            # 4. 返回结果（严格适配前端格式）
            return Response({
                "code": 200,
                "message": "success",
                "answer": answer
            }, status=status.HTTP_200_OK)

        except Exception as e:
            # 异常处理（保证前端能降级到本地mock）
            logger.error(f"❌ 智能客服处理失败：{str(e)}", exc_info=True)
            return Response({
                "code": 500,
                "message": "服务器内部错误",
                "answer": ""
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ========== 新增：9. 管理员查看有采集人脸的用户列表 ==========
class FaceCollectedUsersView(APIView):
    """
    管理员专属：获取所有有采集人脸样本的用户列表（去重）
    接口路径：/api/admin/face-collected-users/
    返回：[{id, username, email, sample_count}, ...]
    """
    permission_classes = [IsStaffUser]  # 仅管理员可访问

    def get(self, request):
        try:
            from .models import FaceSample

            # 1. 查询所有有人脸样本的用户ID（去重）
            user_ids = FaceSample.objects.values_list("user_id", flat=True).distinct()
            # 2. 查询这些用户的基本信息
            users = User.objects.filter(id__in=user_ids).values("id", "username", "email")

            # 3. 补充每个用户的人脸样本数量
            user_list = []
            for user in users:
                sample_count = FaceSample.objects.filter(user_id=user["id"]).count()
                user_list.append({
                    "id": user["id"],
                    "username": user["username"],
                    "email": user["email"],
                    "sample_count": sample_count  # 该用户采集的人脸样本数
                })

            logger.info(f"✅ 管理员{request.user.id}获取有采集人脸的用户列表，共{len(user_list)}个用户")
            return Response({
                "code": 200,
                "message": "获取成功",
                "data": user_list
            }, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"❌ 管理员获取采集人脸用户列表失败：{str(e)}", exc_info=True)
            return Response({
                "code": 500,
                "error": str(e),
                "message": "获取采集人脸用户列表失败"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# ========== 新增：10. 管理员按用户ID筛选识别记录 ==========
class UserRecognitionRecordsView(APIView):
    """
    管理员专属：按用户ID筛选识别记录
    接口路径：/api/admin/user-records/
    参数：?user_id=xxx（必传）
    返回：该用户的所有识别记录（分页）
    """
    permission_classes = [IsStaffUser]  # 仅管理员可访问
    pagination_class = StandardResultsSetPagination  # 复用分页配置

    def get(self, request):
        try:
            from .models import RecognitionRecord
            from .serializers import RecognitionRecordSerializer

            # 1. 获取并校验用户ID参数
            user_id = request.query_params.get("user_id")
            if not user_id or not user_id.isdigit():
                return Response({
                    "code": 400,
                    "message": "参数错误：user_id必须为有效数字"
                }, status=status.HTTP_400_BAD_REQUEST)
            user_id = int(user_id)

            # 2. 校验用户是否存在
            if not User.objects.filter(id=user_id).exists():
                return Response({
                    "code": 404,
                    "message": f"用户ID{user_id}不存在"
                }, status=status.HTTP_404_NOT_FOUND)

            # 3. 筛选该用户的识别记录（按时间倒序）
            queryset = RecognitionRecord.objects.filter(user_id=user_id).order_by("-created_at")

            # 4. 分页处理（复用已有分页配置）
            paginator = self.pagination_class()
            paginated_queryset = paginator.paginate_queryset(queryset, request)
            serializer = RecognitionRecordSerializer(paginated_queryset, many=True)

            logger.info(f"✅ 管理员{request.user.id}筛选用户{user_id}的识别记录，共{queryset.count()}条")
            return paginator.get_paginated_response({
                "code": 200,
                "message": "筛选成功",
                "data": serializer.data
            })

        except Exception as e:
            logger.error(f"❌ 管理员筛选用户识别记录失败：{str(e)}", exc_info=True)
            return Response({
                "code": 500,
                "error": str(e),
                "message": "筛选用户识别记录失败"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)