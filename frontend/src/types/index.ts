/** 当前登录用户 */
export interface User {
  id: number
  username: string
  /** UTC，无时区后缀 */
  created_at: string
}

/** 注册 / 登录返回的令牌与用户信息 */
export interface Token {
  access_token: string
  token_type: string
  user: User
}

export interface UserCreate {
  username: string
  password: string
}

export interface UserLogin {
  username: string
  password: string
}

/** 列表接口通用分页参数：limit 默认 50、最大 200；offset 默认 0 */
export interface PaginationParams {
  limit?: number
  offset?: number
}

/** 课程（知识库单元） */
export interface Course {
  id: number
  name: string
  description: string
  user_id: number | null
  /** UTC，无时区后缀 */
  created_at: string
}

export interface CourseCreate {
  name: string
  description?: string
}

export interface CourseUpdate {
  name?: string | null
  description?: string | null
}

export type DocumentStatus = 'pending' | 'processing' | 'ready' | 'failed'

export interface DocumentOut {
  id: number
  course_id: number
  filename: string
  /** 物理存储文件名（UUID + 扩展名，仅作内部标识） */
  stored_name: string
  /** 受鉴权保护的原文访问地址：/api/v1/documents/{id}/file，需携带令牌以 Blob 方式请求 */
  file_url: string
  /** pdf / docx / pptx / md / markdown / txt */
  file_type: string
  file_size: number
  status: DocumentStatus
  chunk_count: number
  error_message: string | null
  created_at: string
}

export interface Source {
  index: number
  document_id: number | null
  filename: string | null
  page: number | null
  content: string
  score: number | null
}

export type MessageRole = 'user' | 'assistant'

export interface Message {
  id: number
  conversation_id: number
  role: MessageRole
  content: string
  sources: Source[] | null
  created_at: string
}

export interface Conversation {
  id: number
  course_id: number
  title: string
  created_at: string
  updated_at: string
}

export interface ConversationDetail extends Conversation {
  messages: Message[]
}

export interface ChatRequest {
  course_id: number
  question: string
  conversation_id?: number | null
}

export interface MetaEvent {
  conversation_id: number
}

export interface DoneEvent {
  conversation_id: number
  message_id: number
}

export interface ErrorEvent {
  message: string
  partial: boolean
}

/** SSE 流式问答回调 */
export interface StreamHandlers {
  onMeta?: (data: MetaEvent) => void
  onSources?: (data: Source[]) => void
  onDelta?: (content: string) => void
  onDone?: (data: DoneEvent) => void
  onError?: (data: ErrorEvent) => void
}

/** 前端聊天消息（含本地临时状态） */
export interface ChatMessage {
  id?: number
  role: MessageRole
  content: string
  sources: Source[] | null
  created_at?: string
  /** 助手消息正在等待首个增量 */
  pending?: boolean
  /** 请求或流内错误提示 */
  error?: string | null
  /** 前置错误 HTTP 状态码；0 表示网络/超时等无响应错误 */
  errorStatus?: number
  /** 用户主动停止生成 */
  stopped?: boolean
  /** 请求在建立 SSE 流之前失败（如 502/403/404/422 或网络错误），可一键重试或编辑问题后重发 */
  retryable?: boolean
}
