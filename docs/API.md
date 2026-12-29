# 后端接口文档（前端对接版）

> 项目：基于 RAG 的专业课程学习知识库问答系统  
> 后端技术栈：FastAPI + LangChain + Chroma + SQLite + JWT  
> 文档对应代码：`backend/app/api/v1/*`、`backend/app/api/deps.py`、`backend/app/schemas/*`

## 1. 基本信息

| 项目 | 说明 |
| --- | --- |
| 本地开发地址 | `http://localhost:8000` |
| 接口统一前缀 | `/api/v1` |
| 数据格式 | 除文件上传（`multipart/form-data`）和流式问答（`text/event-stream`）外，均为 `application/json`（UTF-8） |
| 在线调试 | `http://localhost:8000/docs`（Swagger UI，右上角 Authorize 可填 Bearer Token）、`/redoc`、`/openapi.json` |
| CORS 允许来源 | `http://localhost:5173`、`http://127.0.0.1:5173`（前后端分离开发时前端跑在 5173） |
| 时间格式 | ISO 8601 字符串，如 `2026-12-28T10:58:55`。**注意：时间为 UTC 且不带时区后缀**，前端展示时请转换为本地时间（+8 小时） |
| 鉴权方式 | **除 `GET /`（健康检查）、`POST /api/v1/auth/register`（注册）、`POST /api/v1/auth/login`（登录）外，其余 `/api/v1/*` 接口均需请求头 `Authorization: Bearer <access_token>`** |
| 权限范围 | 课程、文档、会话均归属创建者用户；只能查询/操作当前登录用户自己的数据，访问他人资源返回 `403`，未携带有效令牌返回 `401` |

### 1.1 通用错误格式

- 业务错误（`HTTPException`）统一返回：

```json
{ "detail": "课程不存在" }
```

- 请求参数校验失败（422，FastAPI 默认 Pydantic 校验）返回：

```json
{
  "detail": [
    {
      "type": "string_too_short",
      "loc": ["body", "name"],
      "msg": "String should have at least 1 character",
      "input": ""
    }
  ]
}
```

### 1.2 状态码约定

| 状态码 | 含义 |
| --- | --- |
| 200 | 成功（查询、更新、SSE 流建立） |
| 201 | 创建成功（注册、新增课程、上传文档） |
| 204 | 删除成功，无响应体 |
| 400 | 参数/文件不合法（格式不支持、文件为空、用户名去除空格后不足 3 位等） |
| 401 | 未登录、缺少令牌、令牌无效/过期、用户名或密码错误 |
| 403 | 已登录但无权访问他人资源（课程、文档、会话） |
| 404 | 资源不存在（课程、文档、会话） |
| 409 | 冲突（注册时用户名已存在、同课程上传重复内容文档、文档处理中重建索引） |
| 413 | 文件超过 50MB |
| 422 | 请求体字段校验失败 |
| 500 | 服务内部异常 |
| 502 | 知识库检索失败（问答接口在建立流之前调用 Embedding 等检索环节失败） |

### 1.3 接口总览

> 鉴权列：`公开` = 无需令牌；`Bearer` = 需请求头 `Authorization: Bearer <access_token>`。

| 模块 | 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- | --- |
| 系统 | GET | `/` | 公开 | 健康检查，返回纯文本 `OK` |
| 认证 | POST | `/api/v1/auth/register` | 公开 | 注册用户并直接返回令牌 |
| 认证 | POST | `/api/v1/auth/login` | 公开 | 登录并返回令牌 |
| 认证 | GET | `/api/v1/auth/me` | Bearer | 获取当前登录用户信息 |
| 课程 | GET | `/api/v1/courses` | Bearer | 当前用户的课程列表 |
| 课程 | POST | `/api/v1/courses` | Bearer | 新建课程（自动归属当前用户） |
| 课程 | GET | `/api/v1/courses/{course_id}` | Bearer | 课程详情 |
| 课程 | PUT | `/api/v1/courses/{course_id}` | Bearer | 更新课程 |
| 课程 | DELETE | `/api/v1/courses/{course_id}` | Bearer | 删除课程（级联清理文档、向量、会话） |
| 文档 | POST | `/api/v1/documents` | Bearer | 上传文档（PDF/DOCX/PPTX/MD/TXT）并自动解析、切分、向量化、入库 |
| 文档 | GET | `/api/v1/documents?course_id=` | Bearer | 文档列表（按课程查询） |
| 文档 | GET | `/api/v1/documents/{document_id}` | Bearer | 文档详情（校验归属） |
| 文档 | GET | `/api/v1/documents/{document_id}/file` | Bearer | 查看/预览原文（校验归属，内联返回原文件） |
| 文档 | DELETE | `/api/v1/documents/{document_id}` | Bearer | 删除文档并清理向量与原始文件 |
| 文档 | POST | `/api/v1/documents/{document_id}/reindex` | Bearer | 重建文档索引（重新解析、切分、向量化） |
| 问答 | POST | `/api/v1/chat/stream` | Bearer | SSE 流式问答（自动创建/关联会话并保存历史） |
| 会话 | GET | `/api/v1/conversations` | Bearer | 当前用户的会话列表（可按课程过滤） |
| 会话 | GET | `/api/v1/conversations/{conversation_id}` | Bearer | 会话详情（含全部消息与引用来源） |
| 会话 | DELETE | `/api/v1/conversations/{conversation_id}` | Bearer | 删除会话及其消息 |

---

## 2. 系统接口

### 2.1 健康检查

`GET /`

- 无需前缀，返回 `text/plain` 纯文本 `OK`，状态码 `200`。
- 可用于前端或运维探活，公开接口。

### 2.2 查看原文（受鉴权保护）

`GET /api/v1/documents/{document_id}/file`

- 需要请求头：`Authorization: Bearer <token>`，且文档必须属于当前用户的课程（否则 `403` / `404`）。
- 响应：`200`，文件二进制流，`Content-Disposition: inline; filename*=...`（原始文件名），`Content-Type` 按扩展名设置（PDF / TXT / Markdown 浏览器内联预览，DOCX / PPTX 会触发下载）。
- 失败：`401` 未登录或令牌无效；`403` 无权访问该文档所属课程；`404` 文档不存在或原始文件不存在。
- `/uploads` 静态挂载已移除，不能再通过裸 URL 绕过鉴权访问原始文件。
- `DocumentOut.file_url` 返回该受保护接口地址 `/api/v1/documents/{document_id}/file`，前端不可直接作为 `<a href>` / `<iframe src>` 打开（浏览器不会自动附带 Authorization 头），需通过 axios 携带令牌获取：

```ts
// 获取文档 Blob 并在新标签页预览（PDF / TXT / Markdown）
async function previewDocument(fileUrl: string, filename: string) {
  const { data } = await api.get(fileUrl.replace(/^\/api\/v1/, ''), {
    responseType: 'blob',
  })
  const objectUrl = URL.createObjectURL(data)
  window.open(objectUrl, '_blank')
  // 如需下载：创建 <a download={filename} href={objectUrl}> 并 click
}
```

---

## 3. 认证（注册 / 登录 / JWT）

> 采用 JWT（HS256）无状态鉴权，密码使用 bcrypt 加盐哈希存储，不保存明文。  
> 令牌有效期默认 7 天（`ACCESS_TOKEN_EXPIRE_MINUTES=10080`，可在后端 `.env` 修改）。服务端不维护令牌黑名单，“退出登录”由前端清除本地保存的令牌即可。

### 3.1 注册

`POST /api/v1/auth/register`

- 公开接口，`Content-Type: application/json`
- 请求体（`UserCreate`）：

| 字段 | 类型 | 必填 | 约束 | 说明 |
| --- | --- | --- | --- | --- |
| `username` | string | 是 | 3–50 字符，首尾空格自动去除，全局唯一 | 用户名 |
| `password` | string | 是 | 6–128 字符 | 密码（明文传输，生产环境应走 HTTPS） |

```json
{ "username": "alice", "password": "secret123" }
```

- 成功：`201`，返回 `Token`（注册即登录，前端可直接保存 `access_token`）

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "username": "alice",
    "created_at": "2026-12-28T13:28:23"
  }
}
```

- 失败响应：

| 状态码 | detail | 触发条件 |
| --- | --- | --- |
| 400 | `用户名至少需要 3 个字符` | 用户名去除首尾空格后不足 3 个字符（如全为空格） |
| 409 | `用户名已存在` | 用户名已被注册 |
| 422 | 校验错误数组 | 用户名不在 3–50 位、密码不在 6–128 位、缺少字段 |

### 3.2 登录

`POST /api/v1/auth/login`

- 公开接口，`Content-Type: application/json`
- 请求体（`UserLogin`）：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `username` | string | 是 | 用户名（首尾空格自动去除） |
| `password` | string | 是 | 密码 |

```json
{ "username": "alice", "password": "secret123" }
```

- 成功：`200`，返回 `Token`（结构同 3.1）
- 失败：`401` `{ "detail": "用户名或密码错误" }`（用户不存在或密码错误统一返回该提示）；`422` 缺少字段
- 响应头包含 `WWW-Authenticate: Bearer`

### 3.3 获取当前登录用户

`GET /api/v1/auth/me`

- 需要请求头：`Authorization: Bearer <access_token>`
- 成功：`200`，`UserOut`

```json
{ "id": 1, "username": "alice", "created_at": "2026-12-28T13:28:23" }
```

- 失败：
  - `401` `{ "detail": "未登录或缺少访问令牌" }` —— 未携带 `Authorization` 头、不是 `Bearer` 方案或令牌为空；
  - `401` `{ "detail": "登录已过期或令牌无效，请重新登录" }` —— 令牌签名错误、格式错误、已过期，或令牌对应的用户已不存在。

### 3.4 令牌使用方式

```http
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

- 令牌载荷包含 `sub`（用户 ID 字符串）、`iat`（签发时间）、`exp`（过期时间）。
- 前端收到任意受保护接口的 `401` 时，清除本地令牌并跳转登录页。
- 公开接口（注册、登录、健康检查）无需携带令牌，即使带了也不会影响。

---

## 4. 课程管理

> 课程即“知识库”单元：一个课程下可以上传若干文档，问答时按 `course_id` 只在对应课程的知识库中检索。  
> **鉴权要求**：本模块所有接口需 `Bearer` 令牌；课程创建时自动绑定 `user_id = 当前用户 id`，列表只返回当前用户的课程；访问他人课程返回 `403`。

### 4.1 获取课程列表

`GET /api/v1/courses`

- 需要请求头：`Authorization: Bearer <token>`
- 请求参数：无
- 返回范围：仅当前登录用户的课程
- 排序：按 `id` 倒序（最新创建的在前）
- 查询参数：`limit`（int，默认 50，范围 1–200）、`offset`（int，默认 0）；不传时默认只返回最新 50 条，前端如需“全部课程”请循环/调大 `limit`
- 响应：`200`，`CourseOut[]`

```json
[
  {
    "id": 2,
    "name": "操作系统",
    "description": "操作系统原理课程笔记与复习资料",
    "user_id": 1,
    "created_at": "2026-12-28T10:58:55"
  },
  {
    "id": 1,
    "name": "数据结构",
    "description": "",
    "user_id": 1,
    "created_at": "2026-12-28T09:30:12"
  }
]
```

### 4.2 新建课程

`POST /api/v1/courses`

- 需要请求头：`Authorization: Bearer <token>`
- `Content-Type: application/json`
- 请求体（`CourseCreate`）：

| 字段 | 类型 | 必填 | 约束 | 说明 |
| --- | --- | --- | --- | --- |
| `name` | string | 是 | 1–100 字符，首尾空格会被自动去除 | 课程名称 |
| `description` | string | 否 | 默认 `""` | 课程描述 |

```json
{ "name": "操作系统", "description": "操作系统原理课程笔记与复习资料" }
```

- 响应：`201`，`CourseOut`（`user_id` 为当前用户 ID）；`401` 未登录；`422` 名称不合法（含去除首尾空格后为空，如纯空白字符串）

### 4.3 获取课程详情

`GET /api/v1/courses/{course_id}`

- 需要请求头：`Authorization: Bearer <token>`
- 路径参数：`course_id`（int）
- 成功：`200`，`CourseOut`
- 失败：`404` `{ "detail": "课程不存在" }`；`403` `{ "detail": "无权访问该课程" }`（课程存在但属于其他用户）

### 4.4 更新课程

`PUT /api/v1/courses/{course_id}`

- 需要请求头：`Authorization: Bearer <token>`
- 请求体（`CourseUpdate`，字段均可选，只更新传入的非 `null` 字段）：

| 字段 | 类型 | 必填 | 约束 | 说明 |
| --- | --- | --- | --- | --- |
| `name` | string \| null | 否 | 1–100 字符，首尾空格自动去除 | 新名称 |
| `description` | string \| null | 否 | 无 | 新描述 |

```json
{ "description": "更新后的课程描述" }
```

- 成功：`200`，更新后的 `CourseOut`
- 失败：`404` 课程不存在；`403` 无权访问该课程；`422` 字段校验失败（`name` 去除首尾空格后为空也会返回 `422`）
- 注意：传 `null` 等价于不修改该字段，无法通过该接口清空描述（可传 `""`）。

### 4.5 删除课程

`DELETE /api/v1/courses/{course_id}`

- 需要请求头：`Authorization: Bearer <token>`
- 级联清理：
  1. 删除该课程所有文档（`documents` 表记录）；
  2. 删除对应上传的物理文件；
  3. 删除该课程在 Chroma 中的全部向量切片；
  4. 删除该课程的所有会话及消息；
  5. 删除课程本身。
- 成功：`204`（无响应体）
- 失败：`404` 课程不存在；`403` 无权访问该课程

> 前端建议删除前弹窗二次确认，因为该操作会同时删除该课程的历史会话与知识库内容，不可恢复。

---

## 5. 文档管理

> **鉴权要求**：本模块所有接口需 `Bearer` 令牌，且只能操作当前用户自己课程下的文档，越权返回 `403`。

### 5.1 上传文档（自动入库）

`POST /api/v1/documents`

- 需要请求头：`Authorization: Bearer <token>`
- `Content-Type: multipart/form-data`
- 表单字段：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `course_id` | int | 是 | 所属课程 ID（必须是当前用户的课程） |
| `file` | File | 是 | 文档文件，文件名需带正确后缀 |

- 支持的文件后缀：`.pdf`、`.docx`、`.pptx`、`.md`、`.markdown`、`.txt`（不支持 `.doc`、扫描版无文字层 PDF）
- 同课程内容去重：服务端按文件内容 SHA-256 判断，同一课程下已存在相同内容的文档时返回 `409`，不同课程允许上传相同内容
- 并发控制：文档解析与向量化受 `INGEST_MAX_CONCURRENCY`（默认 2）限制，避免多个长请求同时占用 Embedding 接口
- 大小限制：单文件最大 50MB（超过返回 `413`）
- 处理流程（**异步后台执行**）：保存文件并创建 `processing` 记录后立即返回 → 后台任务在并发闸门内解析提取文字、切分（chunk_size=500，overlap=50）、调用 Embedding 接口向量化、写入 Chroma（按 `course_id` 隔离）→ 回写文档状态为 `ready` 或 `failed`
- 请求示例（axios，已配置 Authorization 拦截器）：

```ts
const form = new FormData()
form.append('course_id', String(courseId))
form.append('file', file)
const { data } = await api.post('/documents', form, { timeout: 120000 })
```

- 响应：`201`，`DocumentOut`（上传接口立即返回，此时 `status` 为 `processing`；后续通过 `GET /api/v1/documents/{document_id}` 轮询直到 `ready` / `failed`）

创建成功示例（后台处理中）：

```json
{
  "id": 3,
  "course_id": 2,
  "filename": "操作系统笔记.md",
  "stored_name": "5f0c...e9.md",
  "file_url": "/api/v1/documents/3/file",
  "file_type": "md",
  "file_size": 1086,
  "status": "processing",
  "chunk_count": 0,
  "error_message": null,
  "created_at": "2026-12-28T10:35:52"
}
```

后台入库成功后 `GET /api/v1/documents/{document_id}` 返回 `status="ready"` 且 `chunk_count` 大于 0；解析/入库失败示例（文件已保存、记录已创建，但未写入向量库）：

```json
{
  "id": 4,
  "course_id": 2,
  "filename": "扫描件.pdf",
  "stored_name": "a1b2...c3.pdf",
  "file_url": "/api/v1/documents/4/file",
  "file_type": "pdf",
  "file_size": 204800,
  "status": "failed",
  "chunk_count": 0,
  "error_message": "文档入库失败：未提取到文本内容（可能是扫描件或空文档）",
  "created_at": "2026-12-28T10:36:10"
}
```

- `status` 取值说明：

| 值 | 含义 |
| --- | --- |
| `processing` | 处理中（上传或重建索引后立即返回该状态，后台入库完成后变为 `ready` / `failed`） |
| `pending` | 待处理（模型保留状态，当前流程不会出现） |
| `ready` | 已解析并完成向量入库，可被问答检索到 |
| `failed` | 解析或入库失败，原因见 `error_message`（该文件不会被问答引用） |

- 错误响应：

| 状态码 | detail 示例 | 触发条件 |
| --- | --- | --- |
| 400 | `仅支持 .docx, .markdown, .md, .pdf, .pptx, .txt 格式的文件` | 后缀不在支持列表或文件名为空 |
| 400 | `文件内容为空` | 0 字节文件 |
| 401 | `未登录或缺少访问令牌` / `登录已过期或令牌无效，请重新登录` | 未携带或无效令牌 |
| 403 | `无权访问该课程` | 课程属于其他用户 |
| 404 | `课程不存在` | `course_id` 无效 |
| 409 | `该课程下已存在相同内容的文档：《xxx》` | 同课程重复内容文件 |
| 413 | `文件大小超过 50MB 限制` | 文件过大 |
| 422 | 校验错误数组 | 缺少 `course_id` 或 `file` |

- 前端注意事项：
  - 上传接口只等待文件传输完成，解析与向量化在后台进行；上传请求可保留适当超时（大文件可设 120s）。
  - 返回 `status === 'processing'` 时，定时轮询 `GET /api/v1/documents/{document_id}`（建议 1.5–2s）直到 `ready` / `failed`：`ready` 提示成功，`failed` 提示 `error_message`。
  - 也可通过 `GET /api/v1/documents?course_id=` 刷新文档列表观察状态（见 5.2）；后台服务重启时未完成的 `processing` 文档会被标记为 `failed`，可再次重建索引。

### 5.2 获取文档列表

`GET /api/v1/documents?course_id={course_id}`

- 需要请求头：`Authorization: Bearer <token>`
- 查询参数：`course_id`（int，必填），所属课程 ID；`limit`（int，默认 50，范围 1–200）、`offset`（int，默认 0）
- 排序：按 `id` 倒序（最新上传的在前）
- 响应：`200`，`DocumentOut[]`（结构见 8.4）

```json
[
  {
    "id": 3,
    "course_id": 2,
    "filename": "操作系统笔记.md",
    "stored_name": "5f0c...e9.md",
    "file_url": "/api/v1/documents/3/file",
    "file_type": "md",
    "file_size": 1086,
    "status": "ready",
    "chunk_count": 4,
    "error_message": null,
    "created_at": "2026-12-28T10:35:52"
  }
]
```

- 错误响应：

| 状态码 | detail 示例 | 触发条件 |
| --- | --- | --- |
| 401 | `登录已过期或令牌无效，请重新登录` | 未登录或令牌无效 |
| 403 | `无权访问该课程` | 课程属于其他用户 |
| 404 | `课程不存在` | `course_id` 对应课程不存在 |
| 422 | 校验错误数组 | 缺少 `course_id` 或类型错误 |

### 5.3 获取文档详情

`GET /api/v1/documents/{document_id}`

- 需要请求头：`Authorization: Bearer <token>`
- 成功：`200`，`DocumentOut`
- 失败：`401` 未登录或令牌无效；`404` `{ "detail": "文档不存在" }`；`403` `{ "detail": "无权访问该课程" }`（文档所属课程属于其他用户）

### 5.4 删除文档

`DELETE /api/v1/documents/{document_id}`

- 需要请求头：`Authorization: Bearer <token>`
- 清理内容：删除数据库记录，提交成功后清理该文档在 Chroma 中的全部向量切片并删除原始物理文件
- 不影响课程本身与其他文档、历史会话
- 成功：`204`（无响应体）
- 失败：`404` `{ "detail": "文档不存在" }`；`403` `{ "detail": "无权访问该课程" }`（文档所属课程属于其他用户）

> 前端建议删除前二次确认；删除后该文档内容不再被问答检索引用，且不可恢复。

### 5.5 重建索引

`POST /api/v1/documents/{document_id}/reindex`

- 需要请求头：`Authorization: Bearer <token>`
- 请求体：无
- 处理流程（**异步后台执行**，与上传一致）：校验后将文档置为 `processing` 并立即返回 → 后台读取已保存的原始文件，重新解析、切分（chunk_size=500，overlap=50）、调用 Embedding 向量化、覆盖写入 Chroma 向量切片 → 回写状态为 `ready` / `failed` 与 `chunk_count`
- 可用于重试此前入库失败（`failed`）的文档，或刷新已有文档的向量索引
- 响应：`200`，`DocumentOut`（接口立即返回 `status="processing"`；后台完成后通过 `GET /api/v1/documents/{document_id}` 查询结果，失败时 `error_message` 以 `重建索引失败：` 开头、`chunk_count=0`）
- 错误响应：

| 状态码 | detail 示例 | 触发条件 |
| --- | --- | --- |
| 400 | `原始文件不存在，无法重建索引` | 文档记录存在但物理文件已丢失 |
| 409 | `文档正在处理中，请稍后再试` | 文档处于 `processing` 状态（如并发重建） |
| 401 | `未登录或缺少访问令牌` / `登录已过期或令牌无效，请重新登录` | 未登录或令牌无效 |
| 403 | `无权访问该课程` | 文档所属课程属于其他用户 |
| 404 | `文档不存在` | `document_id` 无效 |

- 前端注意事项：
  - 接口立即返回 `processing`，请求期间与后台处理期间都应展示处理中状态并禁用重复操作。
  - 轮询 `GET /api/v1/documents/{document_id}` 直到 `ready`（成功）或 `failed`（提示 `error_message`）。

---

## 6. 问答接口（SSE 流式）

> **鉴权要求**：需 `Authorization: Bearer <token>`，且课程与会话必须归属当前用户。流式请求同样使用普通 HTTP 请求头传递令牌。

### 6.1 发起问答

`POST /api/v1/chat/stream`

- 需要请求头：`Authorization: Bearer <token>`、`Content-Type: application/json`
- 请求体（`ChatRequest`）：

| 字段 | 类型 | 必填 | 约束 | 说明 |
| --- | --- | --- | --- | --- |
| `course_id` | int | 是 | — | 检索限定在该课程的知识库内 |
| `question` | string | 是 | 1–2000 字符，首尾空格自动去除；纯空白返回 `422` | 用户问题 |
| `conversation_id` | int \| null | 否 | 不传或传 `null` 表示新建会话；传入已有会话 ID 表示继续多轮对话（必须属于当前用户且属于该课程） | 会话 ID |

```json
{
  "course_id": 2,
  "question": "死锁产生的四个必要条件是什么？",
  "conversation_id": null
}
```

- 建立流之前的同步校验（返回普通 JSON 错误，而不是 SSE）：

| 状态码 | detail | 条件 |
| --- | --- | --- |
| 401 | `未登录或缺少访问令牌` / `登录已过期或令牌无效，请重新登录` | 未携带或无效令牌 |
| 403 | `无权访问该课程` | `course_id` 属于其他用户 |
| 403 | `无权访问该会话` | `conversation_id` 属于其他用户 |
| 404 | `课程不存在` | `course_id` 对应课程不存在 |
| 404 | `会话不存在` | 传了 `conversation_id`，但会话不存在或不属于当前课程 |
| 502 | `知识库检索失败：...` | 检索阶段失败，如调用 Embedding 接口做向量召回时出错。此时不会创建新会话、也不会保存本次用户问题（对已有会话同样不写入），前端可保留当前界面后重试 |
| 422 | 校验错误数组 | `question` 为空/纯空白/超长、缺少 `course_id` 等 |

- 校验通过后返回 `200`，响应头：

```
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache
X-Accel-Buffering: no
```

### 6.2 SSE 事件协议

后端按以下顺序推送命名事件（`event:` + `data:`，每个事件之间空行分隔；服务端每约 15 秒会发送 `: ping - ...` 注释行用于保活，**前端解析时必须忽略以 `:` 开头的行**）：

| 顺序 | event | data（JSON） | 说明 |
| --- | --- | --- | --- |
| 1 | `meta` | `{ "conversation_id": number }` | 本次问答所属会话 ID。首轮问答未传 `conversation_id` 时后端自动创建（绑定当前用户），标题取问题前 30 个字符；前端需保存该 ID 供下一轮追问使用 |
| 2 | `sources` | `SourceOut[]`（见 6.4） | 检索命中并用于回答的引用片段列表；可能为空数组 `[]`。回答正文中的 `[1]`、`[2]` 与这里的 `index` 一一对应 |
| 3... | `delta` | `{ "content": string }` | 回答文本增量（逐 token），前端按顺序拼接即得到完整回答；可能包含 `\n`、Markdown、LaTeX 标记 |
| 最后 | `done` | `{ "conversation_id": number, "message_id": number }` | 生成完成且助手消息已写入数据库，`message_id` 为助手消息 ID |
| 最后（异常时） | `error` | `{ "message": string, "partial": boolean }` | 流式生成或保存失败。`partial=true` 表示已有部分回答（后端会保存已生成的部分内容并照常持久化），前端应保留已拼接内容并提示错误；`partial=false` 表示无回答内容 |

**一次成功问答的原始 SSE 流示例：**

```
event: meta
data: {"conversation_id": 1}

event: sources
data: [{"index": 1, "document_id": 1, "filename": "os_notes.md", "page": 1, "content": "死锁是指多个进程因竞争资源而造成的一种互相等待的现象。死锁产生的四个必要条件是：互斥条件、请求与保持条件、不剥夺条件、循环等待条件。", "score": 0.5515}]

event: delta
data: {"content": "死锁产生"}

event: delta
data: {"content": "的四个必要条件是："}

event: done
data: {"conversation_id": 1, "message_id": 2}
```

> 以上 `delta` 仅为简化示例，实际会按 token 拆成很多个 `delta` 事件（例如几十个）。

### 6.3 行为说明（前端必读）

1. **会话自动关联与历史保存**：后端先完成检索，检索成功后才会为本次请求保存用户消息并写入数据库（新会话此时才创建，`user_id` 自动设为当前用户，标题取问题前 30 个字符）；流式结束后新增一条 `role="assistant"` 消息（`content` 为完整回答，`sources` 为引用列表）。检索失败（502）不会产生任何会话或消息记录。
2. **多轮上下文**：携带 `conversation_id` 时，后端会把该会话最近 10 条历史消息（`HISTORY_WINDOW=10`）带入 Prompt，模型可理解“它/那这个条件”等指代。
3. **检索（多路召回 + 重排）**：在该课程的知识库内执行「语义向量召回（bge-m3 + MMR）+ BM25 关键词召回（jieba 分词）」两路召回，经 RRF（倒数排名融合）合并候选后，再由 `BAAI/bge-reranker-v2-m3` 重排，取最相关的 TopK=5 作为参考资料；重排服务未启用或调用失败时自动降级为 RRF 排序，不中断问答。模型只依据检索到的课程资料回答，并在结论处标注 `[编号]`；资料不足时会回答“根据现有课程资料无法确定”。
4. **无知识库内容**：课程未上传任何可用文档时仍可发起问答，`sources` 返回 `[]`，模型会说明资料不足。
5. **错误发生时机**：`401`/`403`/`404`/`502` 发生在 SSE 开始之前，按普通 JSON 错误处理；流式过程中的 `error` 事件需要前端在 SSE 回调中单独处理。
6. **因为要携带 JSON 请求体与 Authorization 头，不能用原生 `EventSource`（只支持 GET、不能自定义头）**，请使用 `fetch` + `ReadableStream` 手动解析 SSE（示例见第 9 节）。

### 6.4 引用来源结构（`SourceOut`）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `index` | int | 引用编号，对应回答正文里的 `[index]`，从 1 开始 |
| `document_id` | int \| null | 来源文档 ID |
| `filename` | string \| null | 来源文件名（上传时的原始文件名） |
| `page` | int \| null | 页码（PDF 为实际页码，其他类型一般为 1） |
| `content` | string | 命中的文本片段内容 |
| `score` | number \| null | 相关性分数：重排开启且成功时为 reranker 的 `relevance_score`（约 0~1，越高越相关）；重排关闭或失败降级时为 RRF 融合分数（通常 0.01~0.05，越高越相关）。两种模式下的数值含义不同，前端只做展示、不要跨模式比较 |

---

## 7. 会话历史

> **鉴权要求**：需 `Bearer` 令牌，只能看到/操作当前用户自己的会话。

### 7.1 获取会话列表

`GET /api/v1/conversations`

- 需要请求头：`Authorization: Bearer <token>`
- 查询参数：

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `course_id` | int | 否 | 传入则只返回该课程下的会话；不传返回当前用户全部会话。课程不存在返回 `404`，非本人课程返回 `403` |
| `limit` | int | 否 | 分页条数，默认 50，范围 1–200 |
| `offset` | int | 否 | 分页偏移，默认 0 |

- 返回范围：仅当前用户的会话
- 排序：按 `updated_at` 倒序、`id` 倒序（最近有提问的会话排在最前）
- 响应：`200`，`ConversationOut[]`

```json
[
  {
    "id": 1,
    "course_id": 2,
    "title": "死锁产生的四个必要条件是什么？",
    "created_at": "2026-12-28T10:35:55",
    "updated_at": "2026-12-28T10:36:01"
  }
]
```

- 失败响应：

| 状态码 | detail 示例 | 触发条件 |
| --- | --- | --- |
| 401 | `未登录或缺少访问令牌` / `登录已过期或令牌无效，请重新登录` | 未登录或令牌无效 |
| 403 | `无权访问该课程` | `course_id` 属于其他用户 |
| 404 | `课程不存在` | `course_id` 对应课程不存在 |
| 422 | 校验错误数组 | `limit`/`offset`/`course_id` 类型或范围错误 |

### 7.2 获取会话详情（含消息记录）

`GET /api/v1/conversations/{conversation_id}`

- 需要请求头：`Authorization: Bearer <token>`
- 响应：`200`，`ConversationDetail`

```json
{
  "id": 1,
  "course_id": 2,
  "title": "死锁产生的四个必要条件是什么？",
  "created_at": "2026-12-28T10:35:55",
  "updated_at": "2026-12-28T10:36:01",
  "messages": [
    {
      "id": 1,
      "conversation_id": 1,
      "role": "user",
      "content": "死锁产生的四个必要条件是什么？",
      "sources": null,
      "created_at": "2026-12-28T10:35:55"
    },
    {
      "id": 2,
      "conversation_id": 1,
      "role": "assistant",
      "content": "死锁产生的四个必要条件是：\n\n1. 互斥条件\n2. 请求与保持条件\n3. 不剥夺条件\n4. 循环等待条件\n\n只要破坏其中任意一个条件，死锁就不会发生 [1]。",
      "sources": [
        {
          "index": 1,
          "document_id": 1,
          "filename": "os_notes.md",
          "page": 1,
          "content": "死锁产生的四个必要条件是：互斥条件、请求与保持条件、不剥夺条件、循环等待条件。",
          "score": 0.5515
        }
      ],
      "created_at": "2026-12-28T10:36:01"
    }
  ]
}
```

- `messages` 按 `id` 升序（即对话时间顺序）。
- `role` 取值：`user`（提问）、`assistant`（回答，`sources` 为当次引用列表；`user` 消息的 `sources` 为 `null`）。
- 失败：`401` 未登录/令牌无效；`404` `{ "detail": "会话不存在" }`；`404` `{ "detail": "会话所属课程不存在" }`（会话所属课程已缺失）；`403` `{ "detail": "无权访问该会话" }`（会话属于其他用户）

> 前端“历史记录”页：列表用 7.1，点击某条会话后用 7.2 渲染完整对话（助手消息可按 Markdown 渲染并保留引用）；如果希望“重新打开会话继续追问”，把该会话的 `id` 作为 `conversation_id` 传给 `/chat/stream` 即可。

### 7.3 删除会话

`DELETE /api/v1/conversations/{conversation_id}`

- 需要请求头：`Authorization: Bearer <token>`
- 同时删除该会话下所有消息；**不影响课程与知识库文档**
- 成功：`204`（无响应体）
- 失败：`401` 未登录/令牌无效；`404` `{ "detail": "会话不存在" }`；`403` `{ "detail": "无权访问该会话" }`

---

## 8. 数据模型汇总

### 8.1 枚举/固定取值

| 字段 | 取值 |
| --- | --- |
| `Document.status` | `pending` / `processing` / `ready` / `failed` |
| `Message.role` | `user` / `assistant` |

### 8.2 `UserOut` / `Token`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `UserOut.id` | int | 用户 ID |
| `UserOut.username` | string | 用户名（唯一） |
| `UserOut.created_at` | string(datetime) | 注册时间（UTC） |
| `Token.access_token` | string | JWT 访问令牌 |
| `Token.token_type` | string | 固定为 `"bearer"` |
| `Token.user` | `UserOut` | 当前用户信息 |

请求体：`UserCreate { username: string(3–50), password: string(6–128) }`、`UserLogin { username: string, password: string }`。

### 8.3 `CourseOut`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | int | 课程 ID |
| `name` | string | 课程名称 |
| `description` | string | 课程描述（默认空字符串） |
| `user_id` | int \| null | 创建者用户 ID（当前登录用户） |
| `created_at` | string(datetime) | 创建时间（UTC） |

### 8.4 `DocumentOut`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | int | 文档 ID |
| `course_id` | int | 所属课程 ID |
| `filename` | string | 原始文件名（含后缀） |
| `stored_name` | string | 物理存储文件名（UUID + 扩展名，仅作内部标识） |
| `file_url` | string | 受鉴权保护的原文访问地址：`/api/v1/documents/{id}/file`（只读计算字段） |
| `file_type` | string | 文件类型：`pdf` / `docx` / `pptx` / `md` / `markdown` / `txt` |
| `file_size` | int | 文件字节数 |
| `status` | string | 入库状态，见 8.1 |
| `chunk_count` | int | 入库的文本切片数量（失败时为 0） |
| `error_message` | string \| null | 失败原因 |
| `created_at` | string(datetime) | 上传时间（UTC） |

### 8.5 `ConversationOut` / `ConversationDetail`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | int | 会话 ID |
| `course_id` | int | 所属课程 ID |
| `title` | string | 会话标题（创建时取问题前 30 个字符） |
| `created_at` | string(datetime) | 创建时间（UTC） |
| `updated_at` | string(datetime) | 最近更新时间（UTC） |
| `messages` | `MessageOut[]` | 仅 `ConversationDetail` 有，按时间升序 |

### 8.6 `MessageOut`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | int | 消息 ID |
| `conversation_id` | int | 所属会话 ID |
| `role` | string | `user` / `assistant` |
| `content` | string | 消息内容（助手消息为 Markdown + `[n]` 引用标注） |
| `sources` | `SourceOut[] \| null` | 助手消息的引用来源列表 |
| `created_at` | string(datetime) | 消息时间（UTC） |

### 8.7 `SourceOut`

见 6.4。

---

## 9. 前端对接指南

### 9.1 请求封装（axios 建议）

```ts
import axios from 'axios'

const TOKEN_KEY = 'access_token'

export const api = axios.create({
  baseURL: '/api/v1',      // 开发环境由 Vite 代理到 http://localhost:8000
  timeout: 30000,
})

// 请求拦截器：自动附加令牌
api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 响应拦截器：401 统一清除令牌并跳转登录页
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && !error.config?.url?.includes('/auth/')) {
      localStorage.removeItem(TOKEN_KEY)
      // 根据路由方案跳转，例如 router.push('/login') 或 window.location.href = '/login'
    }
    return Promise.reject(error)
  },
)
```

- Vite 开发代理已在 `frontend/vite.config.ts` 配置：`/api` → `http://localhost:8000`。
- 登录/注册成功后保存返回的 `access_token`（建议 `localStorage`）和 `user`（建议 Pinia 用户 store）；发送前用 `/auth/me` 校验令牌有效性。
- 文件上传（`POST /documents`）可单独把 `timeout` 调大到 `120000` 以适配大文件传输；解析与向量化在后台进行，前端轮询文档详情获取最终状态。
- 统一错误处理：`error.response?.data?.detail`，注意 `detail` 可能是字符串也可能是 422 的数组；`401` 已在拦截器处理，`403` 可提示“无权访问”；`409` 需按场景展示后端返回的 `detail`（如用户名已存在、上传了相同内容的文档）。
- 分页：`/courses`、`/documents`、`/conversations` 均支持 `limit`（默认 50，最大 200）和 `offset`；若前端不传参数，超过 50 条的旧数据不会出现在第一页，建议按需传入分页参数或增大 `limit`。

### 9.2 认证相关接口调用示例

```ts
// 注册（成功即返回 token，可直接进入登录态）
const { data: reg } = await api.post('/auth/register', { username, password })

// 登录
const { data: login } = await api.post('/auth/login', { username, password })
localStorage.setItem('access_token', login.access_token)

// 校验令牌 / 获取当前用户
const { data: me } = await api.get('/auth/me')
```

### 9.3 SSE 流式问答调用示例（fetch 手动解析）

```ts
export interface StreamHandlers {
  onMeta?: (data: { conversation_id: number }) => void
  onSources?: (data: Source[]) => void
  onDelta?: (content: string) => void
  onDone?: (data: { conversation_id: number; message_id: number }) => void
  onError?: (data: { message: string; partial: boolean }) => void
}

export async function streamChat(
  payload: { course_id: number; question: string; conversation_id?: number | null },
  handlers: StreamHandlers,
  signal?: AbortSignal,
) {
  const token = localStorage.getItem('access_token')
  const resp = await fetch('/api/v1/chat/stream', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,   // 必须携带令牌
    },
    body: JSON.stringify(payload),
    signal,
  })
  if (resp.status === 401) {
    localStorage.removeItem('access_token')
    throw new Error('登录已过期，请重新登录')
  }
  if (!resp.ok || !resp.body) {
    const err = await resp.json().catch(() => ({}))
    throw new Error(err.detail || `请求失败（${resp.status}）`)
  }

  const reader = resp.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    // SSE 事件以空行分隔，按 \n\n 拆分
    const blocks = buffer.split(/\r?\n\r?\n/)
    buffer = blocks.pop() ?? ''
    for (const block of blocks) {
      let event = 'message'
      const dataLines: string[] = []
      for (const line of block.split(/\r?\n/)) {
        if (line.startsWith(':')) continue          // 忽略 ping 等注释行
        if (line.startsWith('event:')) event = line.slice(6).trim()
        else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
      }
      if (!dataLines.length) continue
      const data = JSON.parse(dataLines.join('\n'))
      if (event === 'meta') handlers.onMeta?.(data)
      else if (event === 'sources') handlers.onSources?.(data)
      else if (event === 'delta') handlers.onDelta?.(data.content)
      else if (event === 'done') handlers.onDone?.(data)
      else if (event === 'error') handlers.onError?.(data)
    }
  }
}
```

使用要点：

- 首轮提问不传 `conversation_id`，收到 `meta` 后把 `conversation_id` 存到当前会话状态；后续追问带上它。
- 发送后立刻把用户消息追加到界面，收到 `delta` 时不断拼接到助手消息气泡；`sources` 先于正文到达，可先暂存，正文拼完后与 `[编号]` 关联展示。
- 支持“停止生成”时用 `AbortController` 中止请求；后端会在连接断开时停止继续读取模型输出（已生成的部分不保证保存）。
- `fetch` 不会经过 axios 拦截器，**必须手动加 `Authorization` 头并手动处理 `401`**。

### 9.4 引用标注渲染建议

- 助手正文是 Markdown，可能包含 `[1]`、`[2]` 这类引用标记：
  - 方案 A（简单）：用 `markdown-it` 渲染后用正则把 `\[(\d+)\]` 替换为可点击的上标/徽标 `<sup class="cite" data-index="1">[1]</sup>`，点击弹出或滚动到对应 `sources` 条目；
  - 方案 B：直接按 `index` 在正文下方列出“参考来源”列表，展示 `filename`、`page`、`content` 摘要和 `score`。
- 若模型生成了超出 `sources` 长度的编号，前端按普通文本处理即可。
- 渲染 Markdown 时请用 `DOMPurify` 消毒（模型输出不可信）。

### 9.5 页面与接口对应关系

| 前端页面/组件 | 使用的接口 |
| --- | --- |
| 登录 / 注册页 | `POST /api/v1/auth/register`、`POST /api/v1/auth/login` |
| 应用初始化 / 路由守卫（校验令牌） | `GET /api/v1/auth/me` |
| 知识库管理页：课程列表/新建/编辑/删除 | `GET/POST/PUT/DELETE /api/v1/courses` |
| 知识库管理页：上传文档、展示解析状态与切片数 | `POST /api/v1/documents` |
| 知识库管理页：文档列表 | `GET /api/v1/documents?course_id=` |
| 知识库管理页：文档详情 | `GET /api/v1/documents/{id}` |
| 知识库管理页：查看原文 | `GET /api/v1/documents/{id}/file`（携带令牌以 Blob 方式请求） |
| 知识库管理页：删除文档、重建索引 | `DELETE /api/v1/documents/{id}`、`POST /api/v1/documents/{id}/reindex` |
| 问答页：课程切换 | `GET /api/v1/courses` |
| 问答页：上传文档、查看文档列表 | `POST /api/v1/documents`、`GET /api/v1/documents?course_id=` |
| 问答页：发起提问 / 续问 / 中止生成 | `POST /api/v1/chat/stream` |
| 历史记录页：会话列表 | `GET /api/v1/conversations?course_id=` |
| 历史记录页：查看某会话完整消息与引用 | `GET /api/v1/conversations/{id}` |
| 历史记录页：删除会话 | `DELETE /api/v1/conversations/{id}` |

### 9.6 常见联调问题

| 现象 | 可能原因 / 处理 |
| --- | --- |
| 接口返回 401 | 未携带 `Authorization: Bearer <token>`，或令牌过期/被篡改；登录/注册接口本身无需令牌，检查是否错误携带；401 时清除令牌并跳登录页 |
| 接口返回 403 且 detail 为“无权访问该课程/会话” | 当前登录账号不是该资源的创建者；确认登录态与 `user_id` 是否切换正确 |
| 注册返回 409 | 用户名已被占用，提示用户更换 |
| 上传返回 409 | 同课程下已存在内容完全相同的文档；展示后端 detail 即可，如需重新解析请对已有文档调用重建索引 |
| 直接打开 `file_url` 返回 401 | `/documents/{id}/file` 需要 `Authorization` 头，浏览器地址栏/`<iframe>` 不会附带令牌；需用 axios `responseType: 'blob'` 获取后通过 `URL.createObjectURL` 预览或下载 |
| 上传后一直是 `processing` | 后台任务正在解析与向量化（受 `INGEST_MAX_CONCURRENCY` 限制）；若服务重启，卡住的文档会转为 `failed` 并提示重建索引 |
| 上传返回 `failed` | 扫描件 PDF 无文字层、文件损坏或为空；直接把 `error_message` 显示给用户 |
| 问答返回 502 | 知识库检索失败（Embedding 等服务异常）；本次不会创建/写入会话，可直接重试 |
| SSE 一直没内容 | 用 Postman 等工具确认接口能正常流式返回；检查前端是否用了原生 `EventSource`（不支持 POST 与自定义头，需改用 fetch 流式读取）；确认 fetch 携带了 `Authorization` 头 |
| 浏览器跨域报错 | 确认前端运行在 `localhost:5173` 或 `127.0.0.1:5173`，否则需在 `backend/.env` 的 `CORS_ORIGINS` 中添加来源 |
| 时间显示差 8 小时 | 后端返回 UTC 无时区时间，前端需自行当作 UTC 解析并转本地时间 |
| 422 错误 | 检查请求体/表单字段类型与必填项，`detail` 数组会指出具体字段位置 |
