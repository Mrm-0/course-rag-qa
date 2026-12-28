import axios, { AxiosError, type AxiosRequestConfig, type AxiosResponse } from 'axios'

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
    return new ApiError(detailToMessage(detail, `请求失败（${status}）`), status, detail)
  }
  if (err instanceof Error) return new ApiError(err.message || '请求失败', 0)
  return new ApiError('请求失败', 0)
}

export const http = axios.create({
  baseURL: API_V1,
  timeout: 30_000,
})

http.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(toApiError(error)),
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
