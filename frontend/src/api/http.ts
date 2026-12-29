import axios, { AxiosError, type AxiosRequestConfig, type AxiosResponse } from 'axios'
import { getToken } from '@/utils/token'

declare module 'axios' {
  export interface AxiosRequestConfig {
    /** 401 时不触发全局登出跳转（如登录/注册本身的错误凭据、启动时校验令牌） */
    skipAuthRedirect?: boolean
  }
}

/** 接口前缀：/api → /api/v1，可在 .env 中通过 VITE_API_BASE_URL 覆盖 */
export function getApiBase(): string {
  const raw = import.meta.env.VITE_API_BASE_URL || '/api'
  return raw.replace(/\/+$/, '')
}

export const API_V1 = `${getApiBase()}/v1`

export class ApiError extends Error {
  status: number
  detail: unknown

  constructor(message: string, status: number, detail?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

/** 把后端 detail（字符串或 422 校验数组）转成可展示文案 */
export function detailToMessage(detail: unknown, fallback: string): string {
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((item) => {
        if (item && typeof item === 'object' && 'msg' in item) {
          const loc = Array.isArray((item as { loc?: unknown }).loc)
            ? (item as { loc: unknown[] }).loc.filter((p) => p !== 'body').join('.')
            : ''
          const msg = String((item as { msg?: unknown }).msg ?? '')
          return loc ? `${loc}: ${msg}` : msg
        }
        return String(item)
      })
      .filter(Boolean)
      .join('；')
  }
  return fallback
}

function statusFallback(status: number): string {
  if (status === 401) return '未登录或登录已过期，请重新登录'
  if (status === 403) return '无权访问该资源'
  if (status === 413) return '文件大小超过限制'
  return `请求失败（${status}）`
}

export function toApiError(err: unknown): ApiError {
  if (err instanceof ApiError) return err
  if (axios.isAxiosError(err)) {
    const axErr = err as AxiosError<{ detail?: unknown }>
    const status = axErr.response?.status ?? 0
    if (status === 0) {
      if (axErr.code === 'ECONNABORTED') return new ApiError('请求超时，请稍后重试', 0)
      return new ApiError('无法连接服务器，请确认后端已启动（http://localhost:8000）', 0)
    }
    const detail = axErr.response?.data?.detail
    return new ApiError(detailToMessage(detail, statusFallback(status)), status, detail)
  }
  if (err instanceof Error) return new ApiError(err.message || '请求失败', 0)
  return new ApiError('请求失败', 0)
}

type UnauthorizedHandler = () => void
let unauthorizedHandler: UnauthorizedHandler | null = null
let lastUnauthorizedAt = 0

/** 注册全局 401 处理（清登录态并跳转登录页），由路由层注入避免循环依赖 */
export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  unauthorizedHandler = handler
}

/** 任意受保护请求收到 401 时调用；短时间内的并发 401 只处理一次 */
export function notifyUnauthorized(): void {
  const now = Date.now()
  if (now - lastUnauthorizedAt < 800) return
  lastUnauthorizedAt = now
  unauthorizedHandler?.()
}

export const http = axios.create({
  baseURL: API_V1,
  timeout: 30_000,
})

http.interceptors.request.use((config) => {
  const token = getToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => response,
  async (error) => {
    if (axios.isAxiosError(error)) {
      const status = error.response?.status ?? 0
      const url = error.config?.url ?? ''
      if (
        status === 401 &&
        !url.includes('/auth/') &&
        !error.config?.skipAuthRedirect
      ) {
        notifyUnauthorized()
      }

      // responseType 为 blob 时，错误响应体也是 Blob，需要先读出 JSON 里的 detail
      const data: unknown = error.response?.data
      if (typeof Blob !== 'undefined' && data instanceof Blob) {
        let detail: unknown
        try {
          const parsed: unknown = JSON.parse(await data.text())
          if (parsed && typeof parsed === 'object' && 'detail' in parsed) {
            detail = (parsed as { detail: unknown }).detail
          }
        } catch {
          /* 非 JSON 错误体，使用默认文案 */
        }
        return Promise.reject(
          new ApiError(detailToMessage(detail, statusFallback(status)), status, detail),
        )
      }
    }
    return Promise.reject(toApiError(error))
  },
)

/** 以下 helper 直接返回响应体，例如 get<Course[]>('/courses') */
export function get<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
  return http.get<unknown, AxiosResponse<T>>(url, config).then((res) => res.data)
}

export function post<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
  return http.post<unknown, AxiosResponse<T>>(url, data, config).then((res) => res.data)
}

export function put<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
  return http.put<unknown, AxiosResponse<T>>(url, data, config).then((res) => res.data)
}

export function del<T = void>(url: string, config?: AxiosRequestConfig): Promise<T> {
  return http.delete<unknown, AxiosResponse<T>>(url, config).then((res) => res.data)
}

export function getErrorMessage(err: unknown): string {
  return toApiError(err).message
}
