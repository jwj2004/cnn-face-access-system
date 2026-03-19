## 基于卷积神经网络的人脸识别系统 - 后端（Django）

该后端提供给前端（Vue3）调用的 REST API，完成：

- 用户注册 / 登录（JWT）
- 用户人脸采集上传
- 用户人脸识别
- 管理员查看近 7 天的人脸识别记录

### 环境准备

```bash
cd backend
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser  # 创建管理员账号（用于后台和管理员接口）
python manage.py runserver 0.0.0.0:8000
```

### 主要接口说明

- **用户注册**
  - `POST /api/auth/register/`
  - body: `{ "username": "...", "password": "...", "email": "..." }`

- **用户登录（JWT）**
  - `POST /api/auth/token/`
  - body: `{ "username": "...", "password": "..." }`
  - 响应中返回 `access` 和 `refresh`，前端携带 `Authorization: Bearer <access>` 访问需要登录的接口。

- **用户人脸采集上传**
  - `POST /api/face/collect/`
  - form-data: `image: <file>`
  - 需要登录（JWT）

- **查看自己的人脸采集记录**
  - `GET /api/face/collect/list/`
  - 需要登录（JWT）

- **人脸识别**
  - `POST /api/face/recognize/`
  - form-data: `image: <file>`
  - 返回是否识别到用户、置信度、识别到的用户信息等，同时在后台保存识别记录。

- **管理员查看近 7 天识别记录**
  - `GET /api/admin/recognitions/recent/`
  - 需要管理员账号（`is_staff = True`）

### 模型集成说明

- 模型调用入口：
  - `face_recognition_app/utils.py` 中的 `extract_embedding_from_image` 和 `recognize_face_from_embedding`
  - `serializers.py` 中 `FaceSampleCreateSerializer.create`
  - `views.py` 中 `FaceRecognitionView.post`
- 你可以在 `extract_embedding_from_image` 中加载你训练好的卷积神经网络模型，完成特征提取，再在 `recognize_face_from_embedding` 中实现向量比对逻辑。

