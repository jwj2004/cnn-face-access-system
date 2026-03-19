## 毕设项目结构（bishe）

建议结构如下：

- `backend/`：Django 后端（人脸识别 API）
- `frontend/`：Vue3 前端（调用后端 API）

你之前的后端代码在 `C:\Users\86133\backend`，可以手动把该文件夹整体移动/复制到 `C:\Users\86133\bishe\backend` 下，这样前后端都在同一个 `bishe` 目录里。

### 是否需要创建虚拟环境？

**推荐创建虚拟环境（venv），但不是强制要求。**

在 Windows PowerShell 下（先进入 backend 目录之后）：

```powershell
cd C:\Users\86133\bishe\backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 0.0.0.0:8000
```

前端在 `frontend` 目录下使用 `npm` 或 `pnpm`/`yarn` 即可，不需要虚拟环境。

