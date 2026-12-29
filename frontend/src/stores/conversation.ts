import { ref } from 'vue'
import { defineStore } from 'pinia'
import * as historyApi from '@/api/history'
import type { Conversation, ConversationDetail } from '@/types'

const PAGE_SIZE = 50

export const useConversationStore = defineStore('conversation', () => {
  const list = ref<Conversation[]>([])
  const loading = ref(false)
  const loadingMore = ref(false)
  const hasMore = ref(false)
  const filterCourseId = ref<number | null>(null)
  const active = ref<ConversationDetail | null>(null)
  const detailLoading = ref(false)

  let listSeq = 0
  let detailSeq = 0

  async function fetchList(
    courseId: number | null = filterCourseId.value,
  ): Promise<Conversation[]> {
    filterCourseId.value = courseId
    const seq = ++listSeq
    loading.value = true
    loadingMore.value = false
    try {
      const data = await historyApi.listConversations(courseId, {
        limit: PAGE_SIZE,
        offset: 0,
      })
      if (seq === listSeq) {
        list.value = data
        hasMore.value = data.length === PAGE_SIZE
      }
      return data
    } finally {
      if (seq === listSeq) loading.value = false
    }
  }

  /** 加载更多会话（保持当前课程筛选条件，按 id 去重追加） */
  async function loadMore(): Promise<Conversation[]> {
    if (loading.value || loadingMore.value || !hasMore.value) return list.value
    const seq = listSeq
    loadingMore.value = true
    try {
      const data = await historyApi.listConversations(filterCourseId.value, {
        limit: PAGE_SIZE,
        offset: list.value.length,
      })
      if (seq !== listSeq) return list.value
      const existing = new Set(list.value.map((c) => c.id))
      list.value = [...list.value, ...data.filter((c) => !existing.has(c.id))]
      hasMore.value = data.length === PAGE_SIZE
      return data
    } finally {
      if (seq === listSeq) loadingMore.value = false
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

  /** 退出登录 / 切换账号时清空会话缓存 */
  function reset(): void {
    listSeq++
    detailSeq++
    list.value = []
    loading.value = false
    loadingMore.value = false
    hasMore.value = false
    filterCourseId.value = null
    active.value = null
    detailLoading.value = false
  }

  return {
    list,
    loading,
    loadingMore,
    hasMore,
    filterCourseId,
    active,
    detailLoading,
    fetchList,
    loadMore,
    fetchDetail,
    clearDetail,
    remove,
    reset,
  }
})
