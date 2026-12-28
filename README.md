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
