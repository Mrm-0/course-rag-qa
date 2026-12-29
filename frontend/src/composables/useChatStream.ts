import { reactive, ref } from 'vue'
import { streamChat } from '@/api/chat'
import { getConversation } from '@/api/history'
import { ApiError } from '@/api/http'
import { useToast } from '@/composables/useToast'
import type { ChatMessage, ConversationDetail } from '@/types'

function isAbortError(err: unknown): boolean {
  return err instanceof Error && err.name === 'AbortError'
}

/**
 * 聊天会话状态与 SSE 流式问答编排。
 * 首轮提问不传 conversation_id，收到 meta 事件后保存后端自动创建的会话 ID，后续追问自动带上。
 */
export function useChatStream() {
  const toast = useToast()
  const conversationId = ref<number | null>(null)
  const messages = ref<ChatMessage[]>([])
  const streaming = ref(false)
  const loadingDetail = ref(false)
  let controller: AbortController | null = null

  function stop(): void {
    controller?.abort()
  }

  function resetChat(): void {
    stop()
    conversationId.value = null
    messages.value = []
  }

  /** 打开历史会话：拉取详情并还原消息与引用来源 */
  async function openConversation(id: number): Promise<ConversationDetail> {
    stop()
    loadingDetail.value = true
    try {
      const detail = await getConversation(id)
      conversationId.value = detail.id
      messages.value = detail.messages.map((m) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        sources: m.sources,
        created_at: m.created_at,
      }))
      return detail
    } catch (err) {
      conversationId.value = null
      messages.value = []
      throw err
    } finally {
      loadingDetail.value = false
    }
  }

  async function send(rawQuestion: string, courseId: number): Promise<void> {
    const question = rawQuestion.trim()
    if (!question || streaming.value) return

    messages.value.push(
      reactive<ChatMessage>({ role: 'user', content: question, sources: null }),
    )
    const assistant = reactive<ChatMessage>({
      role: 'assistant',
      content: '',
      sources: null,
      pending: true,
      error: null,
    })
    messages.value.push(assistant)

    streaming.value = true
    const ac = new AbortController()
    controller = ac
    let metaReceived = false

    try {
      await streamChat(
        { course_id: courseId, question, conversation_id: conversationId.value },
        {
          onMeta: (d) => {
            metaReceived = true
            conversationId.value = d.conversation_id
          },
          onSources: (sources) => {
            assistant.sources = sources
          },
          onDelta: (content) => {
            assistant.pending = false
            assistant.content += content
          },
          onDone: (d) => {
            assistant.id = d.message_id
            assistant.pending = false
          },
          onError: (d) => {
            assistant.pending = false
            assistant.error = d.message
          },
        },
        ac.signal,
      )
    } catch (err) {
      assistant.pending = false
      if (isAbortError(err) || ac.signal.aborted) {
        if (!assistant.content && !assistant.sources?.length) {
          const idx = messages.value.indexOf(assistant)
          if (idx >= 0) messages.value.splice(idx, 1)
        } else {
          assistant.stopped = true
          assistant.error = '已停止生成，已输出内容可能未保存'
        }
      } else {
        const status = err instanceof ApiError ? err.status : 0
        const message = err instanceof Error ? err.message : '请求失败'
        assistant.error = message
        assistant.errorStatus = status
        // 建立 SSE 流之前失败（502/403/404/422/网络错误）时后端未保存本次提问，可直接重试
        const preStream = !metaReceived
        assistant.retryable = preStream && status !== 401
        if (preStream && status !== 401) {
          toast.error(message)
        }
      }
    } finally {
      assistant.pending = false
      if (!assistant.content && !assistant.error) {
        assistant.error = '未收到回答内容，请稍后重试'
      }
      if (controller === ac) {
        controller = null
        streaming.value = false
      }
    }
  }

  return {
    conversationId,
    messages,
    streaming,
    loadingDetail,
    send,
    stop,
    resetChat,
    openConversation,
  }
}
