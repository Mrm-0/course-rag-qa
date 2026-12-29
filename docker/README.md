# 部署说明（Ubuntu + Docker Compose + Nginx）

部署架构：`web`（nginx）对外暴露 HTTP 端口，托管前端构建产物并将 `/api/` 反向代理到 `backend`（FastAPI + Uvicorn）；`backend` 仅在 Docker 内部网络暴露 8000，不直接对宿主机开放。SQLite、上传文件、Chroma 向量库和日志通过宿主机目录挂载持久化。

## 目录结构

```text
.
├── .dockerignore
├── backend/
│   ├── .env                  # 应用密钥与模型配置（不提交、不打入镜像）
│   ├── .env.example
│   ├── data/                 # 挂载到容器 /app/data（app.db、uploads、chroma）
│   └── logs/                 # 挂载到容器 /app/logs
├── frontend/                 # 多阶段构建，产物复制进 nginx 镜像
└── docker/
    ├── docker-compose.yaml
    ├── .env.example
    ├── README.md
    ├── backend/Dockerfile
    └── nginx/
        ├── Dockerfile
        └── default.conf
```

## 准备工作

1. 准备后端环境变量：`backend/.env` 不存在时执行 `cp backend/.env.example backend/.env`，并确认：
   - `SECRET_KEY` 为不少于 32 位的随机字符串（`python3 -c "import secrets; print(secrets.token_hex(32))"`），否则后端启动时会直接报错退出；
   - 至少配置 `LLM_API_KEY`、`EMBEDDING_API_KEY`（以及需要重排时的 `RERANK_API_KEY`）。
2. 准备 Compose 变量：`cd docker && cp .env.example .env`，按需修改 `HTTP_PORT`（默认 80）。
3. 虚拟机已安装 Docker Engine 与 Compose 插件（`docker compose version` 可用）；如启用了 UFW，放行端口：`sudo ufw allow 80/tcp`。

## 首次部署

```bash
cd docker
docker compose up -d --build
```

首次构建会安装 Python 依赖（含 CPU 版 PyTorch）和前端依赖，耗时较长。启动后验证：

```bash
docker compose ps
curl http://127.0.0.1/healthz                         # 返回 ok
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1/api/v1/courses   # 返回 401 说明反向代理正常
```

浏览器访问 `http://<虚拟机IP>/`；Swagger 文档不对外暴露，可在宿主机执行 `curl http://127.0.0.1/api/...` 或进入容器调试。

## 数据与持久化

- `../backend/data:/app/data`：`app.db`、`uploads/`、`chroma/`、`hf_cache/`（本地 Embedding 模型缓存）。
- `../backend/logs:/app/logs`：滚动日志 `app.log`。
- Compose 会强制覆盖 `DATABASE_URL`、`CHROMA_DIR`、`UPLOAD_DIR`、`LOG_DIR` 为容器内路径，`backend/.env` 中这几项无需改动；其余配置（密钥、模型、检索参数）照常生效。
- 部署前本地已有的 `backend/data` 数据会被直接复用；容器默认以 root 运行，挂载目录内新文件属主为 root。

离线脚本在容器内执行（先把资料放到宿主机 `backend/data/course_materials`，容器内对应 `/app/data/course_materials`；建议先停后端，避免 SQLite / Chroma 并发写入）：

```bash
docker compose stop backend
docker compose run --rm backend python scripts/import_courses.py /app/data/course_materials --recursive
docker compose run --rm backend python scripts/rebuild_index.py
docker compose start backend
```

## 日常运维

```bash
docker compose ps                     # 状态与健康检查
docker compose logs -f web backend    # 查看日志
docker compose restart web backend    # 重启
docker compose down                   # 停止并删除容器（数据目录保留）

# 代码更新后重新构建并启动
git pull
docker compose up -d --build
```

## 配置说明

- `docker/nginx/default.conf`：前端 history 模式回退到 `/index.html`；`/assets/` 缓存 1 年，入口 HTML 不缓存；`/api/` 反向代理关闭缓冲并放宽超时（600s），适配 SSE 流式问答与文档入库；请求体上限 60MB，后端自身限制 50MB。
- 后端以单 worker 运行（SQLite 与本地向量库不适合多进程并发写），`uvicorn` 已开启 `--proxy-headers`。
- 仅提供 HTTP。如需 HTTPS，建议在宿主机 nginx/Caddy 终止 TLS 后反代到 `127.0.0.1:${HTTP_PORT}`，或在本目录补充 443 配置与证书挂载。
