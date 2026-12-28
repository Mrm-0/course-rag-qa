import { ref } from 'vue'
import { defineStore } from 'pinia'
import {
  deleteDocument,
  listDocuments,
  reindexDocument,
  uploadDocument,
} from '@/api/document'
import { getErrorMessage } from '@/api/http'
import type { DocumentOut } from '@/types'

/**
 * 按课程缓存文档列表，并统一处理上传 / 删除 / 重建索引后的列表同步，
 * 供知识库管理页、问答页上传弹窗与侧栏数量共用。
 */
export const useDocumentStore = defineStore('document', () => {
  const docsByCourse = ref<Record<number, DocumentOut[]>>({})
  const loadingByCourse = ref<Record<number, boolean>>({})
  const errorByCourse = ref<Record<number, string | null>>({})

  /** 每个课程最近一次请求的序号，避免切换课程时旧响应覆盖新数据 */
  const fetchSeq: Record<number, number> = {}

  function docsOfCourse(courseId: number): DocumentOut[] {
    return docsByCourse.value[courseId] ?? []
  }

  function isLoading(courseId: number): boolean {
    return !!loadingByCourse.value[courseId]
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
    errorByCourse.value[courseId] = null
    try {
      const list = await listDocuments(courseId)
      if (fetchSeq[courseId] === seq) docsByCourse.value[courseId] = list
      return list
    } catch (err) {
      if (fetchSeq[courseId] === seq) errorByCourse.value[courseId] = getErrorMessage(err)
      throw err
    } finally {
      if (fetchSeq[courseId] === seq) loadingByCourse.value[courseId] = false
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

  function clearCourse(courseId: number): void {
    fetchSeq[courseId] = (fetchSeq[courseId] ?? 0) + 1
    delete docsByCourse.value[courseId]
    delete loadingByCourse.value[courseId]
    delete errorByCourse.value[courseId]
  }

  return {
    docsByCourse,
    docsOfCourse,
    isLoading,
    errorOfCourse,
    fetchDocs,
    upload,
    reindex,
    remove,
    clearCourse,
  }
})
