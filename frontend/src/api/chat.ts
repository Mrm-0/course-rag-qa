import { API_V1, detailToMessage } from './http'
import type { ChatRequest, Source, StreamHandlers } from '@/types'

/**
 * SSE 流式问答：POST + fetch ReadableStream 手动解析（原生 EventSource 仅支持 GET）。
 * 事件顺序：meta → sources → delta... → done / error；以 ':' 开头的注释行（ping）会被忽略。
 * 中止请求请传 AbortSignal，中止时抛出 name 为 'AbortError' 的异常。
 */
export async function streamChat(
  payload: ChatRequest,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const resp = await fetch(`${API_V1}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
    body: JSON.stringify(payload),
    signal,
  })

  // 建立流之前的同步错误（404 / 422 / 502）返回的是普通 JSON
  if (!resp.ok || !resp.body) {
    const data: unknown = await resp.json().catch(() => null)
    const detail =
      data && typeof data === 'object' && 'detail' in data
        ? (data as { detail: unknown }).detail
        : undefined
    throw new Error(detailToMessage(detail, `请求失败（${resp.status}）`))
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
