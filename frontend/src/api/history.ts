import { del, get } from './http'
import type { Conversation, ConversationDetail } from '@/types'

/** 会话列表：按 updated_at、id 倒序；courseId 为空则返回全部 */
export function listConversations(courseId?: number | null): Promise<Conversation[]> {
  return get<Conversation[]>('/conversations', {
    params: courseId == null ? undefined : { course_id: courseId },
  })
}

/** 会话详情（含全部消息与引用来源） */
export function getConversation(id: number): Promise<ConversationDetail> {
  return get<ConversationDetail>(`/conversations/${id}`)
}

/** 删除会话及其消息（不影响课程与知识库文档） */
export function deleteConversation(id: number): Promise<void> {
  return del(`/conversations/${id}`)
}
