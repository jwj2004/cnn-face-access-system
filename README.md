\# 基于CNN的人脸识别门禁系统

CNN-based face recognition access control system with Vue + Django + PyTorch



\## 项目介绍

本项目是一套人脸识别门禁系统，前端基于 Vue 开发，后端采用 Django 搭建，核心人脸识别模型通过 PyTorch 训练实现，同时集成智能客服交互功能。



\## 模型文件说明

\### 1. 模型路径

人脸识别模型文件存储路径：D:\\software\\biyesheji\\model\_training\\saved\_model

模型文件格式为 `.pth`（如 `arcface\_face\_recog\_cnn\_bmp\_best.pth`），单个文件大小约 106MB，因超过 GitHub 单文件 100MB 限制，未纳入 Git 版本管理。



\### 2. 部署配置

后端代码通过\*\*绝对路径\*\*加载模型，若需在其他设备部署，需执行以下操作：

1\. 将模型文件放到上述指定路径下；

2\. 若修改模型存放路径，需同步修改后端代码中的模型加载路径：

&#x20;  ```python

&#x20;  # 后端模型加载代码示例

&#x20;  model\_path = r"D:\\software\\biyesheji\\model\_training\\saved\_model\\arcface\_face\_recog\_cnn\_bmp\_best.pth"

&#x20;  # 若改为相对路径（推荐部署时使用），需将模型文件移到项目的 backend/models/ 目录下，然后修改为：

&#x20;  # model\_path = "./backend/models/arcface\_face\_recog\_cnn\_bmp\_best.pth"

\### 3. 模型备份

通过网盘分享的文件：arcface\_face\_recog\_cnn\_bmp\_best.pth 链接: https://pan.baidu.com/s/1NaVukLILz2uwUkKhQuS1xg?pwd=t2a4 提取码: t2a4



技术栈

前端：Vue

后端：Django

模型训练：PyTorch（卷积神经网络 CNN）

其他：智能客服交互模块



运行说明

前端：进入前端目录执行 npm install \&\& npm run serve；

后端：配置 Python 虚拟环境，安装依赖后执行 python manage.py runserver；

确保模型文件路径正确，否则人脸识别功能无法正常运行。

