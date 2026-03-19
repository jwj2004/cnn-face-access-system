from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

# 初始化路由路由器
router = DefaultRouter()

# 1. 人脸样本ViewSet（核心：路径为face/collect，与前端完全匹配）
# 自动生成：GET/POST /face/collect/、GET/PUT/DELETE /face/collect/{id}/ 等路由
router.register(r'face/collect', views.FaceSampleViewSet, basename='face-collect')

# 2. 其他核心ViewSet路由
router.register(r'users', views.UserViewSet, basename='user')
router.register(r'admin/recognition-records', views.AdminRecognitionRecordViewSet, basename='admin-recognition-record')
router.register(r'admin/face-samples', views.AdminFaceSampleViewSet, basename='admin-face-sample')

# 手动路由配置（非ViewSet的独立接口）
urlpatterns = [
    # 人脸采集列表独立接口（兼容前端原有调用，可选保留）
    path('face/collect/list/', views.FaceSampleListView.as_view(), name='face-sample-list'),

    # ========== 新增：自定义登录接口（核心修改） ==========
    path('auth/login/', views.UserLoginView.as_view(), name='user-login'),

    # 用户注册接口
    path('auth/register/', views.UserRegisterView.as_view(), name='user-register'),

    # 人脸识别接口
    path('face/recognize/', views.FaceRecognitionView.as_view(), name='face-recognition'),

    # 智能客服接口
    path("chatbot/", views.ChatBotView.as_view(), name="chat-bot"),

    # ========== 新增：管理员专属接口路由 ==========
    # 管理员查看所有有采集人脸的用户列表
    path('admin/face-collected-users/', views.FaceCollectedUsersView.as_view(), name='admin-face-collected-users'),
    # 管理员按用户ID筛选识别记录
    path('admin/user-records/', views.UserRecognitionRecordsView.as_view(), name='admin-user-records'),

    # ========== 删除：重复的JWT路由（主路由已配置，避免冲突） ==========
    # 注释/删除以下两行
    # path('auth/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    # path('auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    # 加载router自动生成的所有路由（必须放在最后，避免覆盖手动路由）
    path('', include(router.urls)),
]