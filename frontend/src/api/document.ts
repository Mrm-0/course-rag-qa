import type { AxiosProgressEvent } from 'axios'
import { del, get, http, post, toApiError } from './http'
import type { DocumentOut } from '@/types'

export const ALLOWED_EXTENSIONS = ['pdf', 'docx', 'md', 'markdown', 'txt'] as const
export const MAX_FILE_SIZE = 50 * 1024 * 1024

export function getFileExtension(filename: string): string {
  const idx = filename.lastIndexOf('.')
  return idx >= 0 ? filename.slice(idx + 1).toLowerCase() : ''
}

/**
 * 上传文档并同步完成解析 / 切分 / 向量化入库（接口返回时已是最终状态）。
 * 超时放宽至 120s，可传 onProgress 获取上传进度（0-100）。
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

/** 获取某课程的文档列表（按 id 倒序，最新上传在前） */
export function listDocuments(courseId: number): Promise<DocumentOut[]> {
  return get<DocumentOut[]>('/documents', { params: { course_id: courseId } })
}

/** 删除文档：后端同步清理该文档的向量切片与原始文件 */
export function deleteDocument(id: number): Promise<void> {
  return del(`/documents/${id}`)
}

/**
 * 重建文档索引：后端读取已保存的原始文件重新解析、切分、向量化（同步完成）。
 * 与上传一样超时放宽至 120s；重建失败时仍返回 200，但 status 为 failed。
 */
export function reindexDocument(id: number): Promise<DocumentOut> {
  return post<DocumentOut>(`/documents/${id}/reindex`, undefined, { timeout: 120_000 })
}
