import { get, post } from './http'
import type { Token, User, UserCreate, UserLogin } from '@/types'

/** 注册：成功即登录，返回令牌与用户信息（201） */
export function register(payload: UserCreate): Promise<Token> {
  return post<Token>('/auth/register', {
    username: payload.username.trim(),
    password: payload.password,
  })
}

/** 登录：失败返回 401 用户名或密码错误 */
export function login(payload: UserLogin): Promise<Token> {
  return post<Token>('/auth/login', {
    username: payload.username.trim(),
    password: payload.password,
  })
}

/** 获取当前登录用户，用于校验本地令牌有效性 */
export function getMe(): Promise<User> {
  return get<User>('/auth/me', { skipAuthRedirect: true })
}
