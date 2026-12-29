# 🎓 基于 RAG 的专业课程学习知识库问答系统

> 面向课程学习的检索增强生成（RAG）问答平台：把 PDF / Word / PPT / Markdown 等课程资料变成可对话的专属知识库。

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)
![Vue3](https://img.shields.io/badge/Vue-3.5+-42B883?logo=vuedotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-5.6-3178C6?logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-5-646CFF?logo=vite&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-0.3-1C3C3C)
![Chroma](https://img.shields.io/badge/Chroma-0.5+-FF6B6B)
![Docker](https://img.shields.io/badge/Docker%20Compose-部署-2496ED?logo=docker&logoColor=white)

<p>
  <a href="#-功能亮点">✨ 功能亮点</a> ·
  <a href="#-系统架构">🏗️ 系统架构</a> ·
  <a href="#-技术栈">🧰 技术栈</a> ·
  <a href="#-目录结构">📁 目录结构</a> ·
  <a href="#-快速开始">🚀 快速开始</a> ·
  <a href="#-配置说明">⚙️ 配置说明</a> ·
  <a href="#-检索问答流程">🔍 检索问答流程</a> ·
  <a href="#-接口总览">🔌 接口总览</a> ·
  <a href="#-docker-部署">🐳 Docker 部署</a>
</p>

---

## ✨ 功能亮点

### 🤖 核心能力

| 模块 | 能力 | 说明 |
| --- | --- | --- |
| 🗂️ **课程（知识库）管理** | 多课程隔离 | 每个用户可创建多门课程，增删改查；不同课程知识库互不干扰，所有数据按用户归属隔离 |
| 📄 **资料管理** | 多格式解析 | 支持 `.pdf` `.docx` `.pptx` `.md` `.markdown` `.txt`，单文件 ≤ 50MB，PDF/PPT 按页保留来源页码，Word 支持表格文本 |
| ⚡ **异步入库** | 上传即返回 | 上传后立即返回 `processing`，后台完成解析 → 切分 → 向量化 → Chroma 写入并回写状态；前端轮询展示进度，支持失败重试与重建索引 |
| 🔍 **多路检索** | 语义 + 关键词 | `bge-m3` 向量召回 + MMR 去冗余，`jieba + BM25` 关键词召回，RRF 融合，`bge-reranker-v2-m3` 重排（失败自动降级为 RRF） |
| 💬 **流式问答** | SSE 逐字输出 | 基于课程资料回答，只依据检索片段生成内容；答案带 `[1][2]` 引用标注，可停止生成、失败重试、编辑重问 |
| 🕘 **会话历史** | 多轮上下文 | 自动保存问答与引用来源，按课程筛选、分页加载、查看详情、删除会话；多轮对话自动带入最近 10 条历史消息 |
| 🔐 **账号权限** | JWT + 归属校验 | 注册 / 登录 / 令牌校验，密码 bcrypt 哈希；课程、文档、会话均校验归属，越权返回 403 / 404 |

### 🎨 交互与体验

- 🧊 **卡片化 + 响应式界面**：Vue Router 无刷新路由、Pinia 状态管理、宽屏三栏布局与移动端适配。
- ✍️ **Markdown 渲染 + 引用可点击**：回答由 `markdown-it` 渲染并经 `DOMPurify` 消毒，`[n]` 自动转为可点击上标并定位到引用来源。
- 📑 **原文预览与下载**：PDF / TXT / Markdown 可在新标签页内联预览，DOCX / PPTX 触发下载；文件通过携带 Bearer 令牌的 Blob 请求获取。
- 📤 **上传体验**：拖拽或点击上传、实时上传进度、后台处理中状态展示、失败原因直接回显。
- 🔄 **状态自动刷新**：文档列表对 `processing` 状态的文档定时轮询，完成后自动更新状态与切片数。
- 🧭 **问答助手**：预设引导问题、自动滚动到底部、流式打字效果、中止生成、错误卡片带「重试 / 编辑问题」。

### 🛡️ 工程化细节

- 🧵 **全异步后端**：FastAPI + SQLAlchemy AsyncIO + aiosqlite，SSE 长连接与普通接口共存。
- 🚦 **入库并发闸门**：`INGEST_MAX_CONCURRENCY` 限制同时进行的解析 / 向量化任务，避免打满 Embedding 接口。
- 🧹 **资源级联清理**：删除文档 / 课程时同步清理向量切片、原始文件、关联会话与消息；处理中删除文档会回收残留向量。
- ♻️ **中断恢复**：服务重启时自动把遗留的 `processing` 文档标记为 `failed`，提示用户重建索引。
- 📝 **日志与健康检查**：控制台 + 滚动文件日志（`logs/app.log`），请求耗时日志，`/` 与 `/healthz` 健康检查。
- 🧪 **自动化校验**：后端 pytest 覆盖鉴权、权限隔离、异步入库、检索问答、SSE 协议与异常降级；前端 `vue-tsc` 类型检查 + Vite 构建。
- 🐳 **一键容器化**：Docker Compose + Nginx 部署，仅导出 80 端口，支持 SSE 流式转发与长超时。

---

## 🏗️ 系统架构

```mermaid
flowchart LR
    subgraph Client["💻 浏览器"]
        UI["Vue 3 SPA<br/>Vue Router · Pinia · Axios · Fetch SSE"]
    end

    subgraph Host["🖥️ Ubuntu 虚拟机 / Docker Compose"]
        Web["🌐 web 容器<br/>Nginx :80<br/>静态资源 + /api 反向代理"]
        API["⚙️ backend 容器<br/>FastAPI + Uvicorn :8000"]
        subgraph Data["📦 backend/data 挂载目录"]
            SQLite[("SQLite<br/>app.db")]
            Chroma[("Chroma<br/>向量库")]
            Uploads[("uploads/<br/>原始文件")]
        end
        Logs["📝 backend/logs<br/>app.log"]
    end

    subgraph AI["☁️ 外部模型服务（HTTPS）"]
        LLM["DeepSeek Chat<br/>对话生成"]
        Embed["硅基流动<br/>BAAI/bge-m3<br/>Embedding"]
        Rerank["硅基流动<br/>bge-reranker-v2-m3<br/>重排"]
    end

    UI -->|"HTTP /api/v1/*<br/>POST SSE 流式问答"| Web
    Web -->|"proxy_pass HTTP/1.1"| API
    API --> SQLite
    API --> Chroma
    API --> Uploads
    API --> Logs
    API -.->|"HTTPS /chat/completions"| LLM
    API -.->|"HTTPS /embeddings"| Embed
    API -.->|"HTTPS /rerank"| Rerank
```

> 本地开发时前端运行在 `http://localhost:5173`，由 Vite 将 `/api` 代理到 `http://localhost:8000`；生产部署时由 Nginx 托管前端构建产物并反向代理 `/api/`，前端与后端同源。

---

## 🧰 技术栈

| 层次 | 技术 | 用途 |
| --- | --- | --- |
| 🎨 前端 | Vue 3.5、TypeScript 5.6、Vite 5 | 单页应用与构建 |
| 🧩 前端生态 | Vue Router 4、Pinia 2、Axios、markdown-it、DOMPurify | 路由、状态、请求、Markdown 渲染与消毒 |
| ⚙️ 后端 | Python 3.12、FastAPI、Uvicorn、Pydantic v2 | REST API、SSE 流式响应、参数校验 |
| 🗄️ 存储 | SQLite（aiosqlite）、SQLAlchemy 2 Async、Chroma | 业务数据、向量持久化 |
| 🧠 RAG | LangChain、OpenAI 兼容协议、bge-m3、BM25（jieba）、RRF、bge-reranker-v2-m3 | 解析切分、向量化、多路召回与重排 |
| 📄 文档解析 | pypdf、python-docx、python-pptx、markdown | PDF / Word / PPT / Markdown / TXT 文本抽取 |
| 🔐 安全 | PyJWT、bcrypt | JWT 鉴权与密码哈希 |
| 🐳 部署 | Docker Compose、Nginx 1.27 Alpine、Node 20（构建阶段） | 双容器部署、前端构建、反向代理 |
| 🧪 测试 | pytest、httpx / TestClient | 接口与 RAG 流程测试 |

---

## 📁 目录结构

```text
course-rag-qa/
├── backend/                     # FastAPI 后端
│   ├── app/
│   │   ├── api/v1/              # 路由：auth / courses / documents / chat / conversations
│   │   ├── core/                # 配置（config.py）、日志、JWT 与密码
│   │   ├── db/                  # 异步会话、建表与启动恢复
│   │   ├── models/              # User / Course / Document / Conversation / Message
│   │   ├── schemas/             # Pydantic 请求 / 响应模型
│   │   ├── services/
│   │   │   ├── document_service.py   # 文档入库（同步函数 + 后台任务）
│   │   │   ├── chat_service.py       # 问答准备、会话与消息持久化
│   │   │   └── rag/                  # loader / splitter / embeddings / vectorstore / retriever / reranker / chain / prompt
│   │   ├── utils/               # 文件校验、文本、时间工具
│   │   └── main.py              # FastAPI 入口、CORS、日志中间件
│   ├── scripts/                 # 离线脚本：批量导入课程资料、重建向量索引
│   ├── tests/                   # pytest 测试（API / RAG）
│   ├── data/                    # 运行时数据：app.db、uploads/、chroma/（挂载持久化）
│   ├── logs/                    # 运行日志
│   ├── requirements.txt
│   └── .env.example
├── frontend/                    # Vue3 + Vite + TS 前端
│   ├── src/
│   │   ├── api/                 # Axios 封装 + 各业务接口 + SSE 流式问答
│   │   ├── components/          # 消息气泡、上传面板、文档列表、来源列表、弹窗等
│   │   ├── composables/         # useChatStream、useToast
│   │   ├── router/              # 路由与登录守卫
│   │   ├── stores/              # auth / course / document / conversation
│   │   ├── utils/               # Markdown、文件预览、格式化、令牌存储
│   │   └── views/               # ChatView / KnowledgeBaseView / HistoryView / Login / Register
│   ├── .env.development         # 开发环境接口前缀
│   ├── .env.production          # 生产环境接口前缀（/api）
│   └── package.json
├── docker/                      # 容器化部署
│   ├── docker-compose.yaml      # web + backend 双服务编排
│   ├── backend/Dockerfile       # FastAPI 后端镜像
│   ├── nginx/Dockerfile         # 多阶段构建：Node 构建前端 → Nginx 运行
│   ├── nginx/default.conf       # 静态资源、/api 反代、SSE、缓存策略
│   ├── .env.example             # HTTP_PORT 与镜像名
│   └── README.md                # Ubuntu 部署详细说明
├── docs/
│   └── API.md                   # 完整接口文档（字段、SSE 事件、错误码、联调示例）
├── .dockerignore / .gitignore
└── README.md
```

---

## 🚀 快速开始

### 环境要求

| 依赖 | 版本建议 | 备注 |
| --- | --- | --- |
| Python | 3.12+ | 后端运行环境 |
| Node.js | 20+ | 前端构建与开发 |
| 模型 API Key | — | DeepSeek（LLM）+ 硅基流动（Embedding / Rerank），均为 OpenAI 兼容协议 |

### 1️⃣ 启动后端

**Windows（PowerShell）**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# 编辑 .env：填写 SECRET_KEY 与各模型 API Key
uvicorn app.main:app --reload --port 8000
```

**Linux / macOS**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# 编辑 .env：填写 SECRET_KEY 与各模型 API Key
uvicorn app.main:app --reload --port 8000
```

启动后：

| 地址 | 说明 |
| --- | --- |
| `http://localhost:8000/` | 健康检查，返回 `OK` |
| `http://localhost:8000/docs` | Swagger 接口文档（本地开发可访问，Docker 部署不对外暴露） |

### 2️⃣ 启动前端

```bash
cd frontend
npm install
npm run dev
```

打开 `http://localhost:5173`，注册账号后即可创建课程、上传资料并开始问答。

### 3️⃣ 体验流程

```mermaid
flowchart LR
    A["注册 / 登录"] --> B["新建课程"]
    B --> C["上传课程资料<br/>PDF / Word / PPT / MD / TXT"]
    C --> D["后台异步解析并入库<br/>状态 processing → ready"]
    D --> E["课程问答页提问"]
    E --> F["SSE 流式回答<br/>+ 引用来源"]
    F --> G["历史记录查看 / 继续追问"]
```

1. 注册并登录账号。
2. 进入「知识库管理」新建课程，例如《操作系统》。
3. 上传课程资料，等待状态从「处理中」变为「已入库」（状态自动刷新）。
4. 进入「问答」选择课程并提问，查看流式回答与引用来源。
5. 在「历史记录」中按课程筛选、查看详情或删除会话。

---

## ⚙️ 配置说明

后端配置位于 `backend/.env`（参考 `backend/.env.example`）：

| 变量 | 默认值 / 示例 | 说明 |
| --- | --- | --- |
| `SECRET_KEY` | 必填，≥ 32 位随机串 | JWT 签名密钥，生成：`python -c "import secrets; print(secrets.token_hex(32))"` |
| `JWT_ALGORITHM` | `HS256` | JWT 算法 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `10080`（7 天） | 访问令牌有效期 |
| `LLM_API_KEY` | `sk-xxx` | 大模型 API Key |
| `LLM_BASE_URL` | `https://api.deepseek.com` | OpenAI 兼容对话接口地址 |
| `LLM_MODEL` | `deepseek-chat` | 对话模型 |
| `LLM_TEMPERATURE` | `0.3` | 生成温度 |
| `EMBEDDING_API_KEY` | `sk-xxx` | Embedding API Key（仅支持 API，无本地模型依赖） |
| `EMBEDDING_BASE_URL` | `https://api.siliconflow.cn/v1` | OpenAI 兼容 Embedding 接口地址 |
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | 向量化模型 |
| `RERANK_ENABLED` | `true` | 是否启用重排；关闭或调用失败时自动降级为 RRF 排序 |
| `RERANK_BASE_URL` / `RERANK_API_KEY` / `RERANK_MODEL` | 硅基流动 / `BAAI/bge-reranker-v2-m3` | 重排服务配置 |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `500` / `50` | 文本切片大小与重叠 |
| `TOP_K` | `5` | 最终送入 LLM 的片段数量 |
| `DENSE_RECALL_K` / `BM25_RECALL_K` | `10` / `10` | 两路召回数量 |
| `MMR_FETCH_K` / `MMR_LAMBDA` | `20` / `0.6` | 向量召回候选数与 MMR 相关性权重 |
| `RRF_K` / `RERANK_CANDIDATES` | `60` / `10` | RRF 平滑参数与重排候选数 |
| `HISTORY_WINDOW` | `10` | 多轮对话带入的历史消息条数上限 |
| `INGEST_MAX_CONCURRENCY` | `2` | 同时进行的文档解析 / 向量化任务上限 |
| `DATABASE_URL` / `CHROMA_DIR` / `UPLOAD_DIR` / `LOG_DIR` | 默认相对 `backend/` | Docker 部署时由 Compose 覆盖为 `/app/data`、`/app/logs` |
| `CORS_ORIGINS` | `http://localhost:5173` 等 | JSON 数组格式，仅前后端分离开发需要；生产同源访问不涉及跨域 |

> 🔐 `.env` 已被 `.gitignore` 忽略，不会提交到仓库；请勿把真实密钥打进镜像或提交到 Git。

---

## 🔍 检索问答流程

### 1. 文档入库流水线

```mermaid
flowchart LR
    A["上传文件<br/>≤ 50MB"] --> B["保存原件<br/>uploads/"]
    B --> C["创建记录<br/>status=processing"]
    C -->|立即返回 201| D["前端轮询状态"]
    C --> E["后台任务<br/>并发闸门"]
    E --> F["解析文本<br/>PDF/Word/PPT/MD/TXT"]
    F --> G["切分<br/>500 字 / 重叠 50"]
    G --> H["Embedding<br/>bge-m3（API）"]
    H --> I["写入 Chroma<br/>按 course_id 隔离"]
    I --> J["回写 ready / failed"]
```

### 2. 多路召回 + 重排

```mermaid
flowchart TD
    Q["学生提问"] --> E["bge-m3 向量化"]
    E --> D["Chroma 语义召回<br/>MMR 去冗余"]
    Q --> B["jieba 分词<br/>BM25 关键词召回"]
    D --> RRF["RRF 倒数排名融合"]
    B --> RRF
    RRF --> RR["bge-reranker-v2-m3 重排"]
    RR -->|"未启用 / 调用失败"| FALLBACK["降级：保留 RRF 顺序"]
    RR --> TOP["Top-K 片段<br/>带文件名与页码"]
    FALLBACK --> TOP
    TOP --> P["构造带编号的 Prompt<br/>结合历史消息"]
    P --> SSE["SSE 流式生成回答<br/>meta → sources → delta → done"]
```

### 3. 回答与引用

- 回答严格基于检索片段生成，资料不足时明确说明无法确定。
- 回答中的 `[1][2]` 与「引用来源」列表一一对应，点击上标可定位来源卡片并查看原文。
- 生成异常时保留已输出内容并保存部分回答；检索阶段失败返回 `502`，不产生脏会话或脏提问记录。

---

## 🔌 接口总览

完整字段、示例与错误码见 [`docs/API.md`](docs/API.md)。所有业务接口前缀为 `/api/v1`，除注册/登录外均需 `Authorization: Bearer <token>`。

| 模块 | 方法 | 路径 | 说明 |
| --- | --- | --- | --- |
| 认证 | `POST` | `/auth/register` | 注册并返回令牌 |
| 认证 | `POST` | `/auth/login` | 登录并返回令牌 |
| 认证 | `GET` | `/auth/me` | 获取当前用户信息 |
| 课程 | `GET` / `POST` | `/courses` | 课程列表（分页）/ 新建课程 |
| 课程 | `GET` / `PUT` / `DELETE` | `/courses/{id}` | 课程详情 / 更新 / 删除（级联清理文档、向量、文件、会话） |
| 文档 | `POST` | `/documents` | 上传文档，立即返回 `processing`，后台异步入库 |
| 文档 | `GET` | `/documents?course_id=` | 文档列表（分页） |
| 文档 | `GET` | `/documents/{id}` | 文档详情（轮询入库状态） |
| 文档 | `GET` | `/documents/{id}/file` | 原文预览 / 下载（需鉴权） |
| 文档 | `DELETE` | `/documents/{id}` | 删除文档并清理向量与原件 |
| 文档 | `POST` | `/documents/{id}/reindex` | 重建索引（后台异步执行） |
| 问答 | `POST` | `/chat/stream` | SSE 流式问答（`meta` / `sources` / `delta` / `done` / `error`） |
| 历史 | `GET` | `/conversations` | 会话列表（按课程筛选、分页） |
| 历史 | `GET` / `DELETE` | `/conversations/{id}` | 会话详情（消息 + 来源）/ 删除会话 |

---

## 🧾 离线脚本

在 `backend` 目录下执行；建议先停止后端服务，避免 SQLite / Chroma 并发写入。

```bash
# 批量导入课程资料：<资料根目录>/<课程名>/<资料文件>
python scripts/import_courses.py D:/course_materials --username admin --password secret123
python scripts/import_courses.py D:/course_materials --recursive --force   # 递归扫描并覆盖同名文档

# 重建向量索引（不传参数表示全部文档）
python scripts/rebuild_index.py
python scripts/rebuild_index.py --course-id 1
python scripts/rebuild_index.py --failed-only
```

---

## 🐳 Docker 部署

Ubuntu 虚拟机使用 Docker Compose + Nginx 一键部署，仅启动 **2 个容器**：

| 容器 | 基础镜像 | 对外端口 | 作用 |
| --- | --- | --- | --- |
| `web` | `nginx:1.27-alpine` | `${HTTP_PORT:-80} → 80` | 托管前端构建产物，反向代理 `/api/` 到 `backend:8000`（支持 SSE 无缓冲转发） |
| `backend` | `python:3.12-slim` | 仅内部 `8000`（不发布到宿主机） | FastAPI + Uvicorn，单 worker 运行 |

```bash
cd docker
cp .env.example .env
# 确保已准备 backend/.env（SECRET_KEY、模型 API Key）
docker compose up -d --build
```

> ⚠️ **数据目录注意**：不要将本地开发机（尤其 Windows）的 `backend/data` 复制到 Ubuntu。`documents.file_path` 保存的是绝对路径，请保持 `backend/data` 为空，由容器首次启动创建新的 `app.db`，再把资料放到 `backend/data/course_materials` 并在容器内重新导入：
>
> ```bash
> docker compose stop backend
> docker compose run --rm backend python scripts/import_courses.py /app/data/course_materials --recursive --username admin --password <密码>
> docker compose start backend
> ```

访问 `http://<虚拟机IP>/` 即可使用。端口校验、防火墙放行、日志与运维命令详见 [`docker/README.md`](docker/README.md)。

---

## 🧪 测试与校验

```bash
# 后端测试（不需要真实模型 API，使用 Fake 向量库与 Mock LLM）
cd backend
./.venv/Scripts/python.exe -m pytest tests -q      # Windows
# python -m pytest tests -q                        # Linux / macOS

# 前端类型检查 + 生产构建
cd frontend
npm run build
```

测试覆盖：注册登录与鉴权、课程 / 文档 / 会话越权隔离、异步入库成功与失败路径、重建索引、SSE 流式问答事件与来源、检索失败不产生脏会话、分页与去重等。

---

## ❓ 常见问题与说明

| 现象 / 问题 | 原因与处理 |
| --- | --- |
| 上传扫描版 PDF 后入库失败 | 当前仅提取文本层，扫描件无文字层会返回 `failed` 与原因；可先 OCR 后再上传 |
| 上传后长时间处于「处理中」 | 后台正在解析与向量化，受 `INGEST_MAX_CONCURRENCY` 限制；若服务重启，卡住的文档会被标记为 `failed`，可点击重建索引 |
| 问答返回 `502 知识库检索失败` | Embedding 接口不可用或 Key 无效；本次提问未写入会话，可直接重试 |
| 重排接口调用失败 | 自动降级为 RRF 融合排序，问答不中断；日志中会输出告警 |
| 前端登录后接口全部 `401` | 令牌过期或 `SECRET_KEY` 变更，重新登录即可 |
| Docker 部署后 Swagger 打不开 | 生产 Nginx 仅代理 `/api/`，不对外暴露 `/docs`，属预期行为 |
| 并发写入报 SQLite 锁定 | 后端按单 worker 运行；离线导入 / 重建索引前先停后端 |
| 只提供 HTTP 没有 HTTPS | 当前 Compose 仅开放 80 端口；公网访问建议在宿主机 Nginx / Caddy 终止 TLS 后转发到 80 端口 |

---

## 📚 更多文档

- 🧠 [`docs/开发知识点.md`](docs/开发知识点.md)：以本项目为例的 FastAPI 与 Agent / RAG 开发知识点（异步入库 vs Celery、多路检索、SSE、抗幻觉、会话记忆与历史、面试自测题）
- 📘 [`docs/API.md`](docs/API.md)：完整接口文档、请求 / 响应示例、SSE 事件说明、前端联调示例与错误排查
- 🐳 [`docker/README.md`](docker/README.md)：Ubuntu 部署步骤、Nginx 与 Compose 配置说明、数据持久化与日常运维
