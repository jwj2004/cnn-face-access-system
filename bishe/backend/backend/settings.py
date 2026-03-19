import os
import logging
# 新增：显式导入 logging.config 子模块，解决 AttributeError 问题
import logging.config
from pathlib import Path
from datetime import timedelta

# ========== 基础路径配置 ==========
BASE_DIR = Path(__file__).resolve().parent.parent

# ========== 安全配置 ==========
SECRET_KEY = "replace-this-with-a-secure-secret-key"  # 生产环境务必替换为随机字符串
DEBUG = True  # 生产环境改为 False
ALLOWED_HOSTS: list[str] = ["*"]  # 生产环境限制为具体域名，如 ["127.0.0.1", "your-domain.com"]

# ========== 应用注册 ==========
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # DRF 相关
    "rest_framework",
    "rest_framework.authtoken",
    "rest_framework_simplejwt",
    # 跨域相关
    "corsheaders",
    # 自定义应用
    "face_recognition_app",
]

# ========== 中间件配置 ==========
MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",  # 跨域中间件（需放在首位）
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

# ========== URL/模板/WSGI配置 ==========
ROOT_URLCONF = "backend.urls"
WSGI_APPLICATION = "backend.wsgi.application"
ASGI_APPLICATION = "backend.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# ========== 数据库配置 ==========
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        # 生产环境建议改用 MySQL/PostgreSQL
        # "ENGINE": "django.db.backends.mysql",
        # "NAME": "face_recognition",
        # "USER": "root",
        # "PASSWORD": "your-mysql-password",
        # "HOST": "127.0.0.1",
        # "PORT": "3306",
    }
}

# ========== 密码验证 ==========
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# ========== 国际化配置 ==========
LANGUAGE_CODE = "zh-hans"
TIME_ZONE = "Asia/Shanghai"
USE_I18N = True
USE_TZ = False  # 保持和本地时间一致

# ========== 静态/媒体文件配置 ==========
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "static"  # 生产环境执行 python manage.py collectstatic

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"  # 人脸图片/语音文件存储目录
# 确保媒体目录存在
os.makedirs(MEDIA_ROOT, exist_ok=True)

# ========== 默认主键类型 ==========
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ========== DRF 全局配置 ==========
REST_FRAMEWORK = {
    # 认证方式（优先JWT）
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",  # 兼容后台登录
    ),
    # 权限策略（关键修正：默认不强制登录，接口级控制）
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.AllowAny",  # 替换 IsAuthenticated，避免所有接口强制登录
    ),
    # 分页配置
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    # 异常处理
    "EXCEPTION_HANDLER": "rest_framework.views.exception_handler",
}

# ========== JWT 配置 ==========
SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': timedelta(minutes=2000),  # 开发环境延长有效期，生产环境建议缩短
    'REFRESH_TOKEN_LIFETIME': timedelta(days=7),
    "ROTATE_REFRESH_TOKENS": False,
    "BLACKLIST_AFTER_ROTATION": True,
    "ALGORITHM": "HS256",
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),  # 请求头格式：Authorization: Bearer <token>
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# ========== 跨域配置 ==========
CORS_ALLOW_ALL_ORIGINS = True  # 开发环境允许所有跨域，生产环境限制
# 生产环境建议：
# CORS_ALLOWED_ORIGINS = [
#     "http://localhost:8080",
#     "http://127.0.0.1:8080",
# ]
CORS_ALLOW_CREDENTIALS = True  # 允许携带Cookie

# ========== 人脸识别模型配置 ==========
# 模型文件路径（绝对路径，避免相对路径问题）
FACE_MODEL_FILENAME = "arcface_face_recog_cnn_bmp_best.pth"
FACE_MODEL_DIR = Path("D:\\software\\biyesheji\\model_training\\saved_model")
FACE_MODEL_PATH = FACE_MODEL_DIR / FACE_MODEL_FILENAME

# ========== 日志配置（关键：修复日志未初始化问题） ==========
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'console': {
            'level': 'DEBUG',
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
        'file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': BASE_DIR / 'logs/face_recognition.log',
            'formatter': 'verbose',
            'encoding': 'utf-8',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': True,
        },
        'face_recognition_app': {
            'handlers': ['console', 'file'],
            'level': 'DEBUG',
            'propagate': False,
        },
        '__main__': {  # 根日志器
            'handlers': ['console', 'file'],
            'level': 'DEBUG',
            'propagate': False,
        },
    },
}

# 确保日志目录存在
os.makedirs(BASE_DIR / 'logs', exist_ok=True)

# ========== 模型路径校验（带日志输出） ==========
# 初始化日志器（现在 logging.config 已导入，可正常调用）
logging.config.dictConfig(LOGGING)
logger = logging.getLogger(__name__)

# 校验模型目录和文件
if FACE_MODEL_DIR.exists():
    logger.info(f"✅ 模型目录存在：{FACE_MODEL_DIR}")
    # 列出目录下的文件，便于排查
    model_files = [f.name for f in FACE_MODEL_DIR.iterdir() if f.is_file()]
    logger.info(f"📂 模型目录下的文件：{model_files}")

    if FACE_MODEL_PATH.exists():
        logger.info(f"✅ 模型文件存在：{FACE_MODEL_PATH}")
    else:
        logger.error(f"❌ 模型文件不存在：{FACE_MODEL_PATH}")
        logger.error(f"🔍 请检查文件名是否正确，当前目录下的.pth文件：{[f for f in model_files if f.endswith('.pth')]}")
else:
    logger.error(f"❌ 模型目录不存在：{FACE_MODEL_DIR}")

# ========== 文件上传大小限制 ==========
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024  # 5MB
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024  # 5MB