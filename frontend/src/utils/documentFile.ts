import { getDocumentFile } from '@/api/document'

/** 可在浏览器内联预览的类型；DOCX / PPTX 浏览器无法直接渲染，统一走下载 */
const INLINE_MIME: Record<string, string> = {
  pdf: 'application/pdf',
  txt: 'text/plain;charset=utf-8',
  md: 'text/plain;charset=utf-8',
  markdown: 'text/plain;charset=utf-8',
}

export function isPreviewableType(fileType: string): boolean {
  return fileType.toLowerCase() in INLINE_MIME
}

/** 根据扩展名兜底推断类型（用于只有 filename 的引用来源） */
export function fileTypeFromName(filename: string | null | undefined): string {
  if (!filename) return ''
  const idx = filename.lastIndexOf('.')
  return idx >= 0 ? filename.slice(idx + 1).toLowerCase() : ''
}

function triggerDownload(url: string, filename: string): void {
  const a = document.createElement('a')
  a.href = url
  a.download = filename || 'document'
  a.rel = 'noopener'
  document.body.appendChild(a)
  a.click()
  a.remove()
}

/**
 * 携带令牌获取原文：PDF / TXT / Markdown 在新标签页内联预览，DOCX / PPTX 触发下载。
 * 失败时抛出 ApiError（401 已由 http 拦截器统一处理，403/404 文案可展示给用户）。
 */
export async function openDocumentFile(
  documentId: number,
  fileType: string,
  filename: string,
): Promise<void> {
  const type = (fileType || fileTypeFromName(filename)).toLowerCase()
  const inline = type in INLINE_MIME

  // 在用户点击的同步阶段先打开窗口，避免异步拿到 Blob 后被浏览器拦截弹窗
  const previewWindow = inline ? window.open('', '_blank') : null

  try {
    const raw = await getDocumentFile(documentId)
    const blob = inline
      ? new Blob([raw], {
          type: INLINE_MIME[type] ?? (raw.type || 'application/octet-stream'),
        })
      : raw
    const objectUrl = URL.createObjectURL(blob)

    if (inline) {
      if (previewWindow) {
        previewWindow.location.replace(objectUrl)
      } else {
        const opened = window.open(objectUrl, '_blank')
        if (!opened) triggerDownload(objectUrl, filename)
      }
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000)
    } else {
      triggerDownload(objectUrl, filename)
      window.setTimeout(() => URL.revokeObjectURL(objectUrl), 10_000)
    }
  } catch (err) {
    previewWindow?.close()
    throw err
  }
}
