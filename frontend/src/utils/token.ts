const TOKEN_KEY = 'access_token'

/** 读取本地访问令牌；存储不可用（隐私模式等）时返回 null */
export function getToken(): string | null {
  try {
    const token = localStorage.getItem(TOKEN_KEY)
    return token && token.trim() ? token : null
  } catch {
    return null
  }
}

export function setToken(token: string): void {
  try {
    localStorage.setItem(TOKEN_KEY, token)
  } catch {
    /* 存储不可用时仅保留内存状态 */
  }
}

export function clearToken(): void {
  try {
    localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* 忽略存储异常 */
  }
}
