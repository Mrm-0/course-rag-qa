import type { AxiosProgressEvent } from 'axios'
import { del, get, http, post, toApiError } from './http'
import type { DocumentOut, PaginationParams } from '@/types'

export const ALLOWED_EXTENSIONS = ['pdf', 'docx', 'pptx', 'md', 'markdown', 'txt'] as const
export const MAX_FILE_SIZE = 50 * 1024 * 1024
export const DOCUMENT_PAGE_SIZE = 50

export function getFileExtension(filename: string): string {
  const idx = filename.lastIndexOf('.')
  return idx >= 0 ? filename.slice(idx + 1).toLowerCase() : ''
}

/**
 * 上传文档：保存文件后立即返回 processing，解析 / 切分 / 向量化在后台进行，
 * 需轮询 getDocument 直到 ready / failed。
 * 超时放宽至 120s，可传 onProgress 获取上传进度（0-100）。
 * 同课程重复内容（409）、格式不支持（400）、超过 50MB（413）等直接抛出后端 detail。
 */
export function uploadDocument(
  courseId: number,
  file: File,
  onProgress?: (percent: number) => void,
): Promise<DocumentOut> {
  const form = new FormData()
  form.append('course_id', String(courseId))
  form.append('file', file)
  return http
    .post<unknown, { data: DocumentOut }>('/documents', form, {
      timeout: 120_000,
      onUploadProgress: (e: AxiosProgressEvent) => {
        if (!onProgress || !e.total) return
        onProgress(Math.min(100, Math.round((e.loaded / e.total) * 100)))
      },
    })
    .then((res) => res.data)
    .catch((err) => {
      throw toApiError(err)
    })
}

/** 获取某课程的文档列表（按 id 倒序，最新上传在前；支持 limit / offset 分页） */
export function listDocuments(
  courseId: number,
  params: PaginationParams = {},
): Promise<DocumentOut[]> {
  return get<DocumentOut[]>('/documents', {
    params: {
      course_id: courseId,
      limit: params.limit,
      offset: params.offset,
    },
  })
}

/** 获取文档详情（校验归属） */
export function getDocument(id: number): Promise<DocumentOut> {
  return get<DocumentOut>(`/documents/${id}`)
}

/**
 * 获取受鉴权保护的原文二进制内容。
 * 不能直接用 <a href> / <iframe src> 打开 file_url（浏览器不会附带 Authorization），
 * 需通过带令牌的 axios 以 blob 方式获取，再通过 URL.createObjectURL 预览或下载。
 */
export function getDocumentFile(id: number): Promise<Blob> {
  return http
    .get<Blob>(`/documents/${id}/file`, {
      responseType: 'blob',
      timeout: 60_000,
    })
    .then((res) => res.data)
}

/** 删除文档：后端同步清理该文档的向量切片与原始文件 */
export function deleteDocument(id: number): Promise<void> {
  return del(`/documents/${id}`)
}

/**
 * 重建文档索引：后端将文档置为 processing 并立即返回，后台重新解析、切分、向量化，
 * 需轮询 getDocument 直到 ready / failed。
 */
export function reindexDocument(id: number): Promise<DocumentOut> {
  return post<DocumentOut>(`/documents/${id}/reindex`, undefined, { timeout: 120_000 })
}
