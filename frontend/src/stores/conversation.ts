import { ref } from 'vue'
import { defineStore } from 'pinia'
import * as historyApi from '@/api/history'
import type { Conversation, ConversationDetail } from '@/types'

export const useConversationStore = defineStore('conversation', () => {
  const list = ref<Conversation[]>([])
  const loading = ref(false)
  const filterCourseId = ref<number | null>(null)
  const active = ref<ConversationDetail | null>(null)
  const detailLoading = ref(false)

  let listSeq = 0
  let detailSeq = 0

  async function fetchList(courseId: number | null = filterCourseId.value): Promise<Conversation[]> {
    filterCourseId.value = courseId
    const seq = ++listSeq
    loading.value = true
    try {
      const data = await historyApi.listConversations(courseId)
      if (seq === listSeq) list.value = data
      return data
    } finally {
      if (seq === listSeq) loading.value = false
    }
  }

  async function fetchDetail(id: number): Promise<ConversationDetail> {
    const seq = ++detailSeq
    detailLoading.value = true
    try {
      const detail = await historyApi.getConversation(id)
      if (seq === detailSeq) active.value = detail
      return detail
    } finally {
      if (seq === detailSeq) detailLoading.value = false
    }
  }

  function clearDetail(): void {
    detailSeq++
    active.value = null
    detailLoading.value = false
  }

  async function remove(id: number): Promise<void> {
    await historyApi.deleteConversation(id)
    list.value = list.value.filter((c) => c.id !== id)
    if (active.value?.id === id) active.value = null
  }

  return {
    list,
    loading,
    filterCourseId,
    active,
    detailLoading,
    fetchList,
    fetchDetail,
    clearDetail,
    remove,
  }
})
