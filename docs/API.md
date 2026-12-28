# 后端接口文档（前端对接版）

> 项目：基于 RAG 的专业课程学习知识库问答系统  
> 后端技术栈：FastAPI + LangChain + Chroma + SQLite  
> 文档对应代码：`backend/app/api/v1/*`、`backend/app/schemas/*`

## 1. 基本信息

| 项目 | 说明 |
| --- | --- |
| 本地开发地址 | `http://localhost:8000` |
| 接口统一前缀 | `/api/v1` |
| 数据格式 | 除文件上传（`multipart/form-data`）和流式问答（`text/event-stream`）外，均为 `application/json`（UTF-8） |
| 在线调试 | `http://localhost:8000/docs`（Swagger UI）、`/redoc`、`/openapi.json` |
| CORS 允许来源 | `http://localhost:5173`、`http://127.0.0.1:5173`（前后端分离开发时前端跑在 5173） |
| 时间格式 | ISO 8601 字符串，如 `2026-12-28T10:58:55`。**注意：时间为 UTC 且不带时区后缀**，前端展示时请转换为本地时间（+8 小时） |
| 鉴权 | 当前版本无登录/鉴权接口，所有接口可直接访问；`user_id` 字段恒为 `null`（数据表已预留用户字段，可后续扩展） |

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
| 201 | 创建成功（新增课程、上传文档） |
| 204 | 删除成功，无响应体 |
| 400 | 参数/文件不合法（格式不支持、文件为空） |
| 404 | 资源不存在（课程、会话） |
| 413 | 文件超过 50MB |
| 422 | 请求体字段校验失败 |
| 500 | 服务内部异常 |
| 502 | 知识库检索失败（问答接口在建立流之前调用 Embedding 接口失败） |

### 1.3 接口总览

| 模块 | 方法 | 路径 | 说明 |
| --- | --- | --- | --- |
| 系统 | GET | `/` | 健康检查，返回纯文本 `OK` |
| 课程 | GET | `/api/v1/courses` | 课程列表 |
| 课程 | POST | `/api/v1/courses` | 新建课程 |
| 课程 | GET | `/api/v1/courses/{course_id}` | 课程详情 |
| 课程 | PUT | `/api/v1/courses/{course_id}` | 更新课程 |
| 课程 | DELETE | `/api/v1/courses/{course_id}` | 删除课程（级联清理文档、向量、会话） |
| 文档 | POST | `/api/v1/documents` | 上传文档并自动解析、切分、向量化、入库 |
| 文档 | GET | `/api/v1/documents?course_id=` | 文档列表（按课程查询） |
| 文档 | DELETE | `/api/v1/documents/{document_id}` | 删除文档并清理向量与原始文件 |
| 文档 | POST | `/api/v1/documents/{document_id}/reindex` | 重建文档索引（重新解析、切分、向量化） |
| 问答 | POST | `/api/v1/chat/stream` | SSE 流式问答（自动创建/关联会话并保存历史） |
| 会话 | GET | `/api/v1/conversations` | 会话列表（可按课程过滤） |
| 会话 | GET | `/api/v1/conversations/{conversation_id}` | 会话详情（含全部消息与引用来源） |
| 会话 | DELETE | `/api/v1/conversations/{conversation_id}` | 删除会话及其消息 |

---

## 2. 系统接口

### 2.1 健康检查

`GET /`

- 无需前缀，返回 `text/plain` 纯文本 `OK`，状态码 `200`。
- 可用于前端或运维探活。

### 2.2 上传文件静态访问（预留）

`GET /uploads/{stored_name}`

- 后端将上传的原始文件挂载在 `/uploads` 静态目录下，供浏览器直接访问原文件。
- 当前 `DocumentOut` 未返回 `stored_name` / `file_path` 字段，前端暂不需要使用；后续如要“查看原文”，可再开放该字段用于拼接 URL。

---

## 3. 课程管理

> 课程即“知识库”单元：一个课程下可以上传若干文档，问答时按 `course_id` 只在对应课程的知识库中检索。

### 3.1 获取课程列表

`GET /api/v1/courses`

- 请求参数：无
- 排序：按 `id` 倒序（最新创建的在前）
- 响应：`200`，`CourseOut[]`

```json
[
  {
    "id": 2,
    "name": "操作系统",
    "description": "操作系统原理课程笔记与复习资料",
    "user_id": null,
    "created_at": "2026-12-28T10:58:55"
  },
  {
    "id": 1,
    "name": "数据结构",
    "description": "",
    "user_id": null,
    "created_at": "2026-12-28T09:30:12"
  }
]
```

### 3.2 新建课程

`POST /api/v1/courses`

- `Content-Type: application/json`
- 请求体（`CourseCreate`）：

| 字段 | 类型 | 必填 | 约束 | 说明 |
| --- | --- | --- | --- | --- |
| `name` | string | 是 | 1–100 字符，首尾空格会被自动去除 | 课程名称 |
| `description` | string | 否 | 默认 `""` | 课程描述 |

```json
{ "name": "操作系统", "description": "操作系统原理课程笔记与复习资料" }
```

- 响应：`201`，`CourseOut`（见 3.1 示例）；422 表示名称不合法。

### 3.3 获取课程详情

`GET /api/v1/courses/{course_id}`

- 路径参数：`course_id`（int）
- 成功：`200`，`CourseOut`
- 失败：`404` `{ "detail": "课程不存在" }`

### 3.4 更新课程

`PUT /api/v1/courses/{course_id}`

- 请求体（`CourseUpdate`，字段均可选，只更新传入的非 `null` 字段）：

| 字段 | 类型 | 必填 | 约束 | 说明 |
| --- | --- | --- | --- | --- |
| `name` | string \| null | 否 | 1–100 字符，首尾空格自动去除 | 新名称 |
| `description` | string \| null | 否 | 无 | 新描述 |

```json
{ "description": "更新后的课程描述" }
```

- 成功：`200`，更新后的 `CourseOut`
- 失败：`404` 课程不存在；`422` 字段校验失败
- 注意：传 `null` 等价于不修改该字段，无法通过该接口清空描述（可传 `""`）。

### 3.5 删除课程

`DELETE /api/v1/courses/{course_id}`

- 级联清理：
  1. 删除该课程所有文档（`documents` 表记录）；
  2. 删除对应上传的物理文件；
  3. 删除该课程在 Chroma 中的全部向量切片；
  4. 删除该课程的所有会话及消息；
  5. 删除课程本身。
- 成功：`204`（无响应体）
- 失败：`404` 课程不存在

> 前端建议删除前弹窗二次确认，因为该操作会同时删除该课程的历史会话与知识库内容，不可恢复。

---

## 4. 文档管理

### 4.1 上传文档（自动入库）

`POST /api/v1/documents`

- `Content-Type: multipart/form-data`
- 表单字段：

| 字段 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `course_id` | int | 是 | 所属课程 ID |
| `file` | File | 是 | 文档文件，文件名需带正确后缀 |

- 支持的文件后缀：`.pdf`、`.docx`、`.md`、`.markdown`、`.txt`（不支持 `.doc`、`.pptx`、扫描版无文字层 PDF）
- 大小限制：单文件最大 50MB（超过返回 `413`）
- 处理流程（**同步完成**）：保存文件 → 解析提取文字 → 切分（chunk_size=500，overlap=50）→ 调用 Embedding 接口向量化 → 写入 Chroma（按 `course_id` 隔离）→ 更新文档状态
- 请求示例（axios）：

```ts
const form = new FormData()
form.append('course_id', String(courseId))
form.append('file', file)
const { data } = await api.post('/documents', form)
```

- 响应：`201`，`DocumentOut`（接口返回时已是最终状态）

成功示例：

```json
{
  "id": 3,
  "course_id": 2,
  "filename": "操作系统笔记.md",
  "file_type": "md",
  "file_size": 1086,
  "status": "ready",
  "chunk_count": 4,
  "error_message": null,
  "created_at": "2026-12-28T10:35:52"
}
```

解析/入库失败示例（文件已保存、记录已创建，但未写入向量库）：

```json
{
  "id": 4,
  "course_id": 2,
  "filename": "扫描件.pdf",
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
| `processing` | 处理中（仅入库过程中短暂的数据库状态，接口响应一般不会返回该值） |
| `pending` | 待处理（模型保留状态，当前流程不会出现） |
| `ready` | 已解析并完成向量入库，可被问答检索到 |
| `failed` | 解析或入库失败，原因见 `error_message`（该文件不会被问答引用） |

- 错误响应：

| 状态码 | detail 示例 | 触发条件 |
| --- | --- | --- |
| 400 | `仅支持 .docx, .markdown, .md, .pdf, .txt 格式的文件` | 后缀不在支持列表或文件名为空 |
| 400 | `文件内容为空` | 0 字节文件 |
| 404 | `课程不存在` | `course_id` 无效 |
| 413 | `文件大小超过 50MB 限制` | 文件过大 |
| 422 | 校验错误数组 | 缺少 `course_id` 或 `file` |

- 前端注意事项：
  - 该请求会等待解析 + 向量化完成，普通文档约需数秒（调用远程 Embedding API），**axios 超时需要调大**（建议 ≥ 60s，大 PDF 可设 120s）。
  - 上传时建议展示 loading 状态；返回后根据 `status === 'ready'` 判断成功，`failed` 时提示 `error_message`。
  - 上传成功后可通过 `GET /api/v1/documents?course_id=` 刷新文档列表（见 4.2）。

### 4.2 获取文档列表

`GET /api/v1/documents?course_id={course_id}`

- 查询参数：`course_id`（int，必填），所属课程 ID
- 排序：按 `id` 倒序（最新上传的在前）
- 响应：`200`，`DocumentOut[]`（结构见 7.3）

```json
[
  {
    "id": 3,
    "course_id": 2,
    "filename": "操作系统笔记.md",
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
| 404 | `课程不存在` | `course_id` 对应课程不存在 |
| 422 | 校验错误数组 | 缺少 `course_id` 或类型错误 |

### 4.3 删除文档

`DELETE /api/v1/documents/{document_id}`

- 清理内容：删除该文档在 Chroma 中的全部向量切片 → 删除已上传的原始物理文件 → 删除 `documents` 表记录
- 不影响课程本身与其他文档、历史会话
- 成功：`204`（无响应体）
- 失败：`404` `{ "detail": "文档不存在" }`

> 前端建议删除前二次确认；删除后该文档内容不再被问答检索引用，且不可恢复。

### 4.4 重建索引

`POST /api/v1/documents/{document_id}/reindex`

- 请求体：无
- 处理流程（**同步完成**，与上传一致）：读取已保存的原始文件 → 重新解析、切分（chunk_size=500，overlap=50）→ 重新调用 Embedding 向量化 → 覆盖写入该文档在 Chroma 中的向量切片 → 更新文档状态与 `chunk_count`
- 可用于重试此前入库失败（`failed`）的文档，或刷新已有文档的向量索引
- 响应：`200`，`DocumentOut`（接口返回时已是最终状态；重建失败时返回 `status="failed"` 且 `error_message` 以 `重建索引失败：` 开头，`chunk_count=0`）
- 错误响应：

| 状态码 | detail 示例 | 触发条件 |
| --- | --- | --- |
| 400 | `原始文件不存在，无法重建索引` | 文档记录存在但物理文件已丢失 |
| 404 | `文档不存在` | `document_id` 无效 |

- 前端注意事项：
  - 该请求同样会等待解析 + 向量化完成，**axios 超时与上传一致调大至 120s**，请求期间展示处理中状态。
  - 返回 `status === 'ready'` 即重建成功；`failed` 时提示 `error_message`。

---

## 5. 问答接口（SSE 流式）

### 5.1 发起问答

`POST /api/v1/chat/stream`

- `Content-Type: application/json`
- 请求体（`ChatRequest`）：

| 字段 | 类型 | 必填 | 约束 | 说明 |
| --- | --- | --- | --- | --- |
| `course_id` | int | 是 | — | 检索限定在该课程的知识库内 |
| `question` | string | 是 | 1–2000 字符 | 用户问题 |
| `conversation_id` | int \| null | 否 | 不传或传 `null` 表示新建会话；传入已有会话 ID 表示继续多轮对话 | 会话 ID |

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
| 404 | `课程不存在` | `course_id` 对应课程不存在 |
| 404 | `会话不存在` | 传了 `conversation_id`，但会话不存在或不属于当前课程 |
| 502 | `知识库检索失败：...` | 调用 Embedding 接口做向量检索时失败 |
| 422 | 校验错误数组 | `question` 为空或超长、缺少 `course_id` 等 |

- 校验通过后返回 `200`，响应头：

```
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache
X-Accel-Buffering: no
```

### 5.2 SSE 事件协议

后端按以下顺序推送命名事件（`event:` + `data:`，每个事件之间空行分隔；服务端每约 15 秒会发送 `: ping - ...` 注释行用于保活，**前端解析时必须忽略以 `:` 开头的行**）：

| 顺序 | event | data（JSON） | 说明 |
| --- | --- | --- | --- |
| 1 | `meta` | `{ "conversation_id": number }` | 本次问答所属会话 ID。首轮问答未传 `conversation_id` 时后端自动创建，标题取问题前 30 个字符；前端需保存该 ID 供下一轮追问使用 |
| 2 | `sources` | `SourceOut[]`（见 5.4） | 检索命中并用于回答的引用片段列表；可能为空数组 `[]`。回答正文中的 `[1]`、`[2]` 与这里的 `index` 一一对应 |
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

### 5.3 行为说明（前端必读）

1. **会话自动关联与历史保存**：每次请求都会在数据库新增一条 `role="user"` 消息；流式结束后新增一条 `role="assistant"` 消息（`content` 为完整回答，`sources` 为引用列表）。`conversation_id` 记录在整次会话下。
2. **多轮上下文**：携带 `conversation_id` 时，后端会把该会话最近 10 条历史消息（`HISTORY_WINDOW=10`）带入 Prompt，模型可理解“它/那这个条件”等指代。
3. **检索**：先对问题做 Embedding，再在该课程的知识库内做 MMR 检索（TopK=5），只依据检索到的课程资料回答，并在结论处标注 `[编号]`；资料不足时会回答“根据现有课程资料无法确定”。
4. **无知识库内容**：课程未上传任何可用文档时仍可发起问答，`sources` 返回 `[]`，模型会说明资料不足。
5. **错误发生时机**：`404`/`502` 发生在 SSE 开始之前，按普通 JSON 错误处理；流式过程中的 `error` 事件需要前端在 SSE 回调中单独处理。
6. **因为要携带 JSON 请求体，不能用原生 `EventSource`（只支持 GET）**，请使用 `fetch` + `ReadableStream` 手动解析 SSE（示例见第 8 节）。

### 5.4 引用来源结构（`SourceOut`）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `index` | int | 引用编号，对应回答正文里的 `[index]`，从 1 开始 |
| `document_id` | int \| null | 来源文档 ID |
| `filename` | string \| null | 来源文件名（上传时的原始文件名） |
| `page` | int \| null | 页码（PDF 为实际页码，其他类型一般为 1） |
| `content` | string | 命中的文本片段内容 |
| `score` | number \| null | 相似度分数（余弦相似度，约 -1~1，越高越相关） |

---

## 6. 会话历史

### 6.1 获取会话列表

`GET /api/v1/conversations`

- 查询参数：

| 参数 | 类型 | 必填 | 说明 |
| --- | --- | --- | --- |
| `course_id` | int | 否 | 传入则只返回该课程下的会话；不传返回全部 |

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

### 6.2 获取会话详情（含消息记录）

`GET /api/v1/conversations/{conversation_id}`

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
- 失败：`404` `{ "detail": "会话不存在" }`

> 前端“历史记录”页：列表页用 6.1，点击某条会话后用 6.2 渲染完整对话（助手消息可按 Markdown 渲染并保留引用）；如果希望“重新打开会话继续追问”，把该会话的 `id` 作为 `conversation_id` 传给 `/chat/stream` 即可。

### 6.3 删除会话

`DELETE /api/v1/conversations/{conversation_id}`

- 同时删除该会话下所有消息；**不影响课程与知识库文档**
- 成功：`204`（无响应体）
- 失败：`404` `{ "detail": "会话不存在" }`

---

## 7. 数据模型汇总

### 7.1 枚举/固定取值

| 字段 | 取值 |
| --- | --- |
| `Document.status` | `pending` / `processing` / `ready` / `failed` |
| `Message.role` | `user` / `assistant` |

### 7.2 `CourseOut`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | int | 课程 ID |
| `name` | string | 课程名称 |
| `description` | string | 课程描述（默认空字符串） |
| `user_id` | int \| null | 创建者，当前恒为 `null` |
| `created_at` | string(datetime) | 创建时间（UTC） |

### 7.3 `DocumentOut`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | int | 文档 ID |
| `course_id` | int | 所属课程 ID |
| `filename` | string | 原始文件名（含后缀） |
| `file_type` | string | 文件类型：`pdf` / `docx` / `md` / `markdown` / `txt` |
| `file_size` | int | 文件字节数 |
| `status` | string | 入库状态，见 7.1 |
| `chunk_count` | int | 入库的文本切片数量（失败时为 0） |
| `error_message` | string \| null | 失败原因 |
| `created_at` | string(datetime) | 上传时间（UTC） |

### 7.4 `ConversationOut` / `ConversationDetail`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | int | 会话 ID |
| `course_id` | int | 所属课程 ID |
| `title` | string | 会话标题（创建时取问题前 30 个字符） |
| `created_at` | string(datetime) | 创建时间（UTC） |
| `updated_at` | string(datetime) | 最近更新时间（UTC） |
| `messages` | `MessageOut[]` | 仅 `ConversationDetail` 有，按时间升序 |

### 7.5 `MessageOut`

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | int | 消息 ID |
| `conversation_id` | int | 所属会话 ID |
| `role` | string | `user` / `assistant` |
| `content` | string | 消息内容（助手消息为 Markdown + `[n]` 引用标注） |
| `sources` | `SourceOut[] \| null` | 助手消息的引用来源列表 |
| `created_at` | string(datetime) | 消息时间（UTC） |

### 7.6 `SourceOut`

见 5.4。

### 7.7 尚未开放的模型

`backend/app/schemas/auth.py` 中已定义 `UserCreate`、`UserLogin`、`UserOut`、`Token`，用于预留的登录注册功能；**当前没有对应的 `/auth` 接口**，前端暂不接入。

---

## 8. 前端对接指南

### 8.1 请求封装（axios 建议）

```ts
import axios from 'axios'

export const api = axios.create({
  baseURL: '/api/v1',      // 开发环境由 Vite 代理到 http://localhost:8000
  timeout: 30000,
})
```

- Vite 开发代理已在 `frontend/vite.config.ts` 配置：`/api` → `http://localhost:8000`。
- 文件上传（`POST /documents`）单独把 `timeout` 调大到 `120000`。
- 统一错误处理：`error.response?.data?.detail`，注意 `detail` 可能是字符串也可能是 422 的数组。

### 8.2 SSE 流式问答调用示例（fetch 手动解析）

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
  const resp = await fetch('/api/v1/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal,
  })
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

### 8.3 引用标注渲染建议

- 助手正文是 Markdown，可能包含 `[1]`、`[2]` 这类引用标记：
  - 方案 A（简单）：用 `markdown-it` 渲染后用正则把 `\[(\d+)\]` 替换为可点击的上标/徽标 `<sup class="cite" data-index="1">[1]</sup>`，点击弹出或滚动到对应 `sources` 条目；
  - 方案 B：直接按 `index` 在正文下方列出“参考来源”列表，展示 `filename`、`page`、`content` 摘要和 `score`。
- 若模型生成了超出 `sources` 长度的编号，前端按普通文本处理即可。
- 渲染 Markdown 时请用 `DOMPurify` 消毒（模型输出不可信）。

### 8.4 页面与接口对应关系

| 前端页面/组件 | 使用的接口 |
| --- | --- |
| 知识库管理页：课程列表/新建/编辑/删除 | `GET/POST/PUT/DELETE /api/v1/courses` |
| 知识库管理页：上传文档、展示解析状态与切片数 | `POST /api/v1/documents` |
| 知识库管理页：文档列表 | `GET /api/v1/documents?course_id=` |
| 知识库管理页：删除文档、重建索引 | `DELETE /api/v1/documents/{id}`、`POST /api/v1/documents/{id}/reindex` |
| 问答页：课程切换 | `GET /api/v1/courses` |
| 问答页：上传文档、查看文档列表 | `POST /api/v1/documents`、`GET /api/v1/documents?course_id=` |
| 问答页：发起提问 / 续问 / 中止生成 | `POST /api/v1/chat/stream` |
| 历史记录页：会话列表 | `GET /api/v1/conversations?course_id=` |
| 历史记录页：查看某会话完整消息与引用 | `GET /api/v1/conversations/{id}` |
| 历史记录页：删除会话 | `DELETE /api/v1/conversations/{id}` |

### 8.5 常见联调问题

| 现象 | 可能原因 / 处理 |
| --- | --- |
| 上传很慢或超时 | 同步等待 Embedding 接口与向量入库，axios timeout 调大；首次调用远程向量接口可能较慢 |
| 上传返回 `failed` | 扫描件 PDF 无文字层、文件损坏或为空；直接把 `error_message` 显示给用户 |
| SSE 一直没内容 | 用 Postman 等工具确认接口能正常流式返回；检查前端是否用了原生 `EventSource`（不支持 POST，需改用 fetch 流式读取） |
| 浏览器跨域报错 | 确认前端运行在 `localhost:5173` 或 `127.0.0.1:5173`，否则需在 `backend/.env` 的 `CORS_ORIGINS` 中添加来源 |
| 时间显示差 8 小时 | 后端返回 UTC 无时区时间，前端需自行当作 UTC 解析并转本地时间 |
| 422 错误 | 检查请求体/表单字段类型与必填项，`detail` 数组会指出具体字段位置 |
