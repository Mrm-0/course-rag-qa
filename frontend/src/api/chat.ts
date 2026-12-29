import { API_V1, ApiError, detailToMessage, notifyUnauthorized } from './http'
import { getToken } from '@/utils/token'
import type { ChatRequest, Source, StreamHandlers } from '@/types'

/**
 * SSE 流式问答：POST + fetch ReadableStream 手动解析（原生 EventSource 仅支持 GET）。
 * fetch 不经过 axios 拦截器，必须手动携带 Authorization 并单独处理 401。
 * 事件顺序：meta → sources → delta... → done / error；以 ':' 开头的注释行（ping）会被忽略。
 * 中止请求请传 AbortSignal，中止时抛出 name 为 'AbortError' 的异常。
 */
export async function streamChat(
  payload: ChatRequest,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const token = getToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    Accept: 'text/event-stream',
  }
  if (token) headers.Authorization = `Bearer ${token}`

  const resp = await fetch(`${API_V1}/chat/stream`, {
    method: 'POST',
    headers,
    body: JSON.stringify(payload),
    signal,
  })

  if (resp.status === 401) {
    notifyUnauthorized()
    throw new ApiError('登录已过期，请重新登录', 401)
  }

  // 建立流之前的同步错误（403 / 404 / 422 / 502）返回的是普通 JSON
  if (!resp.ok || !resp.body) {
    const data: unknown = await resp.json().catch(() => null)
    const detail =
      data && typeof data === 'object' && 'detail' in data
        ? (data as { detail: unknown }).detail
        : undefined
    throw new ApiError(
      detailToMessage(detail, `请求失败（${resp.status}）`),
      resp.status,
      detail,
    )
  }

  const reader = resp.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  const dispatch = (block: string): void => {
    let event = 'message'
    const dataLines: string[] = []
    for (const line of block.split(/\r?\n/)) {
      if (!line || line.startsWith(':')) continue
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
    }
    if (!dataLines.length) return

    let data: unknown
    try {
      data = JSON.parse(dataLines.join('\n'))
    } catch {
      return
    }

    if (event === 'meta') {
      const d = data as { conversation_id?: number }
      if (typeof d.conversation_id === 'number') handlers.onMeta?.({ conversation_id: d.conversation_id })
    } else if (event === 'sources') {
      handlers.onSources?.(Array.isArray(data) ? (data as Source[]) : [])
    } else if (event === 'delta') {
      const d = data as { content?: string }
      if (typeof d.content === 'string') handlers.onDelta?.(d.content)
    } else if (event === 'done') {
      handlers.onDone?.(data as { conversation_id: number; message_id: number })
    } else if (event === 'error') {
      const d = data as { message?: string; partial?: boolean }
      handlers.onError?.({
        message: d.message || '生成回答时出错',
        partial: Boolean(d.partial),
      })
    }
  }

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split(/\r?\n\r?\n/)
    buffer = blocks.pop() ?? ''
    for (const block of blocks) dispatch(block)
  }

  buffer += decoder.decode()
  if (buffer.trim()) dispatch(buffer)
}
