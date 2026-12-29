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
3. **准备空白数据目录（重要）**：不要将开发机（尤其 Windows）上的 `backend/data` 复制到 Ubuntu。`documents.file_path` 记录的是上传时的绝对路径，旧库中的路径在容器内不存在，会导致原文预览失败、重建索引报错。部署时保持 `backend/data` 为空（或删除其中的 `app.db`、`uploads/`、`chroma/`），由容器在首次启动时创建全新的 `app.db`；课程资料通过下方“容器内重新导入资料”流程入库。
4. 虚拟机已安装 Docker Engine 与 Compose 插件（`docker compose version` 可用）；如启用了 UFW，放行端口：`sudo ufw allow 80/tcp`。

## 首次部署

```bash
cd docker
docker compose up -d --build
```

首次构建会安装 Python 与前端依赖，启动后验证：

```bash
docker compose ps
curl http://127.0.0.1/healthz                         # 返回 ok
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1/api/v1/courses   # 返回 401 说明反向代理正常
```

需要预置课程资料时，执行下方“容器内重新导入资料”：把资料放到宿主机 `backend/data/course_materials` 后，在容器内重新导入并生成数据（容器内保存的路径为 `/app/data/uploads/...`）。

浏览器访问 `http://<虚拟机IP>/`；Swagger 文档不对外暴露，可在宿主机执行 `curl http://127.0.0.1/api/...` 或进入容器调试。

## 数据与持久化

- `../backend/data:/app/data`：`app.db`、`uploads/`、`chroma/`。首次启动由容器自动创建，不要从本地拷贝旧的 `app.db`（见“准备工作”）。
- `../backend/logs:/app/logs`：滚动日志 `app.log`。
- Compose 会强制覆盖 `DATABASE_URL`、`CHROMA_DIR`、`UPLOAD_DIR`、`LOG_DIR` 为容器内路径，`backend/.env` 中这几项无需改动；其余配置（密钥、模型、检索参数）照常生效。
- 容器默认以 root 运行，挂载目录内新文件属主为 root；后续如用普通用户在宿主机操作数据目录，注意处理权限。

### 容器内重新导入资料

先把资料放到宿主机 `backend/data/course_materials/<课程名>/<资料文件>`（容器内对应 `/app/data/course_materials`）。导入会新建或复用 `app.db` 中的课程与文档，并把上传路径记录为容器内 `/app/data/uploads/...`；建议先停后端，避免 SQLite / Chroma 并发写入：

```bash
docker compose stop backend
docker compose run --rm backend python scripts/import_courses.py /app/data/course_materials --recursive --username admin --password <密码>
docker compose start backend
```

如果已有多个用户或需要强制覆盖同名文档，按需追加 `--force`，或使用已存在用户而省略 `--password`。导入完成后启动后端，前端即可看到重新导入的课程与文档。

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
