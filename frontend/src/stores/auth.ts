import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import * as authApi from '@/api/auth'
import { clearToken, getToken, setToken } from '@/utils/token'
import { useCourseStore } from './course'
import { useDocumentStore } from './document'
import { useConversationStore } from './conversation'
import type { Token, User, UserCreate, UserLogin } from '@/types'

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(getToken())
  const user = ref<User | null>(null)
  /** 是否已尝试用本地令牌恢复登录态（应用启动时执行一次） */
  const initialized = ref(false)
  let restoring: Promise<void> | null = null

  const isAuthenticated = computed(() => !!token.value)

  function resetUserStores(): void {
    useCourseStore().reset()
    useDocumentStore().reset()
    useConversationStore().reset()
  }

  function setSession(data: Token): void {
    token.value = data.access_token
    setToken(data.access_token)
    user.value = data.user
    resetUserStores()
  }

  function clearSession(): void {
    token.value = null
    user.value = null
    clearToken()
    resetUserStores()
  }

  /** 用本地令牌调用 /auth/me 校验并恢复用户信息；失败时静默清除登录态 */
  async function restore(): Promise<void> {
    if (initialized.value) return
    if (restoring) return restoring
    restoring = (async () => {
      try {
        if (token.value) {
          try {
            user.value = await authApi.getMe()
          } catch {
            clearSession()
          }
        }
      } finally {
        restoring = null
        initialized.value = true
      }
    })()
    return restoring
  }

  async function login(payload: UserLogin): Promise<User> {
    const data = await authApi.login(payload)
    setSession(data)
    initialized.value = true
    return data.user
  }

  async function register(payload: UserCreate): Promise<User> {
    const data = await authApi.register(payload)
    setSession(data)
    initialized.value = true
    return data.user
  }

  /** 退出登录：服务端无黑名单，清除本地令牌与全部业务缓存即可 */
  function logout(): void {
    clearSession()
    initialized.value = true
  }

  return {
    token,
    user,
    initialized,
    isAuthenticated,
    restore,
    login,
    register,
    logout,
  }
})
