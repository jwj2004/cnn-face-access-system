from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

# 导入JWT相关视图（仅保留refresh/verify，删除login以使用自定义登录）
from rest_framework_simplejwt.views import (
    # TokenObtainPairView,  # 注释：改用自定义的UserLoginView处理登录
    TokenRefreshView,
    TokenVerifyView,
)

# 全局路由配置
urlpatterns = [
    # Django后台管理路由（原生admin）
    path('admin/', admin.site.urls),

    # 挂载应用子路由（所有/api/前缀请求转发到face_recognition_app的urls.py）
    # 核心：子路由包含自定义登录、人脸采集、管理员接口等所有业务路由
    path('api/', include('face_recognition_app.urls')),

    # JWT认证路由（统一规整到/api/auth/下，仅保留刷新和验证）
    # path('api/auth/login/', TokenObtainPairView.as_view(), name='token_obtain_pair'),  # 注释：禁用默认JWT登录
    path('api/auth/refresh/', TokenRefreshView.as_view(), name='token_refresh'),  # Token刷新接口
    path('api/auth/verify/', TokenVerifyView.as_view(), name='token_verify'),      # Token验证接口
]

# 开发环境下启用媒体文件访问路由（如人脸图片、上传文件）
# 增加健壮性判断，避免生产环境误启用或配置缺失报错
if settings.DEBUG and hasattr(settings, 'MEDIA_URL') and hasattr(settings, 'MEDIA_ROOT'):
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)