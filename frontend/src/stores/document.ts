import { ref } from 'vue'
import { defineStore } from 'pinia'
import {
  DOCUMENT_PAGE_SIZE,
  deleteDocument,
  getDocument,
  listDocuments,
  reindexDocument,
  uploadDocument,
} from '@/api/document'
import { getErrorMessage } from '@/api/http'
import type { DocumentOut } from '@/types'

const PROCESSING_POLL_INTERVAL = 1500
const PROCESSING_TIMEOUT = 10 * 60 * 1000

/**
 * 按课程缓存文档列表，并统一处理上传 / 删除 / 重建索引 / 分页后的列表同步，
 * 供知识库管理页、问答页上传弹窗与侧栏数量共用。
 */
export const useDocumentStore = defineStore('document', () => {
  const docsByCourse = ref<Record<number, DocumentOut[]>>({})
  const loadingByCourse = ref<Record<number, boolean>>({})
  const loadingMoreByCourse = ref<Record<number, boolean>>({})
  const hasMoreByCourse = ref<Record<number, boolean>>({})
  const errorByCourse = ref<Record<number, string | null>>({})

  /** 每个课程最近一次请求的序号，避免切换课程时旧响应覆盖新数据 */
  const fetchSeq: Record<number, number> = {}
  /** 每个课程已从服务端加载到的偏移量（用于 offset 分页） */
  const nextOffset: Record<number, number> = {}

  function docsOfCourse(courseId: number): DocumentOut[] {
    return docsByCourse.value[courseId] ?? []
  }

  function isLoading(courseId: number): boolean {
    return !!loadingByCourse.value[courseId]
  }

  function isLoadingMore(courseId: number): boolean {
    return !!loadingMoreByCourse.value[courseId]
  }

  function hasMore(courseId: number): boolean {
    return !!hasMoreByCourse.value[courseId]
  }

  function errorOfCourse(courseId: number): string | null {
    return errorByCourse.value[courseId] ?? null
  }

  function upsert(courseId: number, doc: DocumentOut): void {
    const list = docsOfCourse(courseId)
    const exists = list.some((d) => d.id === doc.id)
    docsByCourse.value[courseId] = exists
      ? list.map((d) => (d.id === doc.id ? doc : d))
      : [doc, ...list]
  }

  async function fetchDocs(courseId: number): Promise<DocumentOut[]> {
    const seq = (fetchSeq[courseId] ?? 0) + 1
    fetchSeq[courseId] = seq
    loadingByCourse.value[courseId] = true
    loadingMoreByCourse.value[courseId] = false
    errorByCourse.value[courseId] = null
    try {
      const list = await listDocuments(courseId, {
        limit: DOCUMENT_PAGE_SIZE,
        offset: 0,
      })
      if (fetchSeq[courseId] === seq) {
        docsByCourse.value[courseId] = list
        nextOffset[courseId] = list.length
        hasMoreByCourse.value[courseId] = list.length === DOCUMENT_PAGE_SIZE
      }
      return list
    } catch (err) {
      if (fetchSeq[courseId] === seq) errorByCourse.value[courseId] = getErrorMessage(err)
      throw err
    } finally {
      if (fetchSeq[courseId] === seq) loadingByCourse.value[courseId] = false
    }
  }

  /** 加载当前课程更多文档（按 id 倒序追加并去重） */
  async function loadMoreDocs(courseId: number): Promise<DocumentOut[]> {
    if (
      loadingByCourse.value[courseId] ||
      loadingMoreByCourse.value[courseId] ||
      !hasMoreByCourse.value[courseId]
    ) {
      return docsOfCourse(courseId)
    }
    const seq = fetchSeq[courseId] ?? 0
    loadingMoreByCourse.value[courseId] = true
    try {
      const offset = nextOffset[courseId] ?? docsOfCourse(courseId).length
      const list = await listDocuments(courseId, {
        limit: DOCUMENT_PAGE_SIZE,
        offset,
      })
      if ((fetchSeq[courseId] ?? 0) !== seq) return docsOfCourse(courseId)
      const existing = new Set(docsOfCourse(courseId).map((d) => d.id))
      docsByCourse.value[courseId] = [
        ...docsOfCourse(courseId),
        ...list.filter((d) => !existing.has(d.id)),
      ]
      nextOffset[courseId] = offset + list.length
      hasMoreByCourse.value[courseId] = list.length === DOCUMENT_PAGE_SIZE
      return list
    } finally {
      if ((fetchSeq[courseId] ?? 0) === seq) loadingMoreByCourse.value[courseId] = false
    }
  }

  async function upload(
    courseId: number,
    file: File,
    onProgress?: (percent: number) => void,
  ): Promise<DocumentOut> {
    const doc = await uploadDocument(courseId, file, onProgress)
    upsert(courseId, doc)
    return doc
  }

  async function reindex(courseId: number, doc: DocumentOut): Promise<DocumentOut> {
    // 请求期间先本地标记为 processing，避免重复操作
    upsert(courseId, { ...doc, status: 'processing', error_message: null })
    try {
      const updated = await reindexDocument(doc.id)
      upsert(courseId, updated)
      return updated
    } catch (err) {
      // 前置校验 / 网络错误时恢复原记录
      upsert(courseId, doc)
      throw err
    }
  }

  async function remove(courseId: number, doc: DocumentOut): Promise<void> {
    await deleteDocument(doc.id)
    docsByCourse.value[courseId] = docsOfCourse(courseId).filter((d) => d.id !== doc.id)
  }

  /** 刷新单个文档并同步到列表缓存；请求失败时返回 null（由调用方决定是否重试） */
  async function refreshDoc(courseId: number, docId: number): Promise<DocumentOut | null> {
    try {
      const doc = await getDocument(docId)
      upsert(courseId, doc)
      return doc
    } catch {
      return null
    }
  }

  /** 轮询后台入库/重建任务直到离开 processing 状态或超时，返回最新文档记录 */
  async function waitForProcessing(courseId: number, docId: number): Promise<DocumentOut> {
    const deadline = Date.now() + PROCESSING_TIMEOUT
    let doc = await getDocument(docId)
    upsert(courseId, doc)
    while (
      (doc.status === 'processing' || doc.status === 'pending') &&
      Date.now() < deadline
    ) {
      await new Promise((resolve) => window.setTimeout(resolve, PROCESSING_POLL_INTERVAL))
      doc = await getDocument(docId)
      upsert(courseId, doc)
    }
    return doc
  }

  function clearCourse(courseId: number): void {
    fetchSeq[courseId] = (fetchSeq[courseId] ?? 0) + 1
    delete docsByCourse.value[courseId]
    delete loadingByCourse.value[courseId]
    delete loadingMoreByCourse.value[courseId]
    delete hasMoreByCourse.value[courseId]
    delete errorByCourse.value[courseId]
    delete nextOffset[courseId]
  }

  /** 退出登录 / 切换账号时清空全部课程的文档缓存 */
  function reset(): void {
    for (const key of Object.keys(fetchSeq)) {
      fetchSeq[Number(key)] = (fetchSeq[Number(key)] ?? 0) + 1
    }
    for (const key of Object.keys(nextOffset)) {
      delete nextOffset[Number(key)]
    }
    docsByCourse.value = {}
    loadingByCourse.value = {}
    loadingMoreByCourse.value = {}
    hasMoreByCourse.value = {}
    errorByCourse.value = {}
  }

  return {
    docsByCourse,
    docsOfCourse,
    isLoading,
    isLoadingMore,
    hasMore,
    errorOfCourse,
    fetchDocs,
    loadMoreDocs,
    upload,
    reindex,
    remove,
    refreshDoc,
    waitForProcessing,
    clearCourse,
    reset,
  }
})
