# 基于 RAG 的专业课程学习知识库问答系统

FastAPI + LangChain + Chroma + Vue3 的课程知识库问答系统。

## 目录

- `backend/` FastAPI 后端：文档解析入库、检索问答、会话管理
- `frontend/` Vue3 + Vite + TypeScript 前端
- `docs/` 设计文档与论文素材

## 运行

### 后端

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```

### 前端

```bash
cd frontend
npm install
npm run dev
```

前端开发端口 `5173`，`/api` 请求由 Vite 代理至 `http://localhost:8000`。

## 离线脚本

在 `backend` 目录下执行（建议先停止后端服务，避免与 SQLite / Chroma 并发写入）：

```bash
# 批量导入课程资料：<资料根目录>/<课程名>/<资料文件>
python scripts/import_courses.py D:/course_materials --username admin --password secret123
python scripts/import_courses.py D:/course_materials --recursive --force   # 递归扫描并覆盖同名文档

# 重建向量索引（不传参数表示全部文档）
python scripts/rebuild_index.py
python scripts/rebuild_index.py --course-id 1
python scripts/rebuild_index.py --failed-only
```

## Docker 部署

Ubuntu 虚拟机可使用 Docker Compose + Nginx 一键部署（nginx 托管前端并反代 `/api/` 到 FastAPI 后端）：

```bash
cd docker
cp .env.example .env
docker compose up -d --build
```

部署前需先准备好 `backend/.env`（至少配置有效的 `SECRET_KEY` 与模型 API Key）。数据通过 `backend/data`、`backend/logs` 持久化，详细说明见 [`docker/README.md`](docker/README.md)。
