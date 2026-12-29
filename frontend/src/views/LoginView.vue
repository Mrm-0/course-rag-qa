<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getErrorMessage } from '@/api/http'
import { useToast } from '@/composables/useToast'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const toast = useToast()

const form = reactive({ username: '', password: '' })
const submitting = ref(false)
const errorMsg = ref('')
const showPassword = ref(false)

const registerLink = computed(() => ({
  name: 'register',
  query: typeof route.query.redirect === 'string' ? { redirect: route.query.redirect } : undefined,
}))

/** 仅允许跳回站内路径，避免开放重定向 */
function safeRedirect(): string {
  const raw = typeof route.query.redirect === 'string' ? route.query.redirect : ''
  if (
    raw.startsWith('/') &&
    !raw.startsWith('//') &&
    !raw.startsWith('/login') &&
    !raw.startsWith('/register')
  ) {
    return raw
  }
  return '/chat'
}

function validate(): string {
  const username = form.username.trim()
  if (!username) return '请输入用户名'
  if (username.length < 3) return '用户名至少需要 3 个字符'
  if (username.length > 50) return '用户名不能超过 50 个字符'
  if (!form.password) return '请输入密码'
  return ''
}

async function submit(): Promise<void> {
  if (submitting.value) return
  const invalid = validate()
  if (invalid) {
    errorMsg.value = invalid
    return
  }
  submitting.value = true
  errorMsg.value = ''
  try {
    await auth.login({ username: form.username, password: form.password })
    toast.success('登录成功')
    await router.replace(safeRedirect())
  } catch (err) {
    errorMsg.value = getErrorMessage(err)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="auth-wrap">
    <section class="auth-card glass glass--strong">
      <header class="auth-card__head">
        <span class="auth-card__mark" aria-hidden="true"></span>
        <h1 class="auth-card__title">欢迎回来</h1>
        <p class="auth-card__sub">登录后即可管理课程知识库，并基于课程资料提问</p>
      </header>

      <form class="auth-form" @submit.prevent="submit">
        <label class="field">
          <span class="field__label">用户名<em>*</em></span>
          <input
            v-model="form.username"
            class="input"
            type="text"
            name="username"
            autocomplete="username"
            maxlength="50"
            placeholder="3–50 个字符"
            :disabled="submitting"
            @input="errorMsg = ''"
          />
        </label>

        <label class="field">
          <span class="field__label">密码<em>*</em></span>
          <div class="pwd-wrap">
            <input
              v-model="form.password"
              class="input pwd-wrap__input"
              :type="showPassword ? 'text' : 'password'"
              name="password"
              autocomplete="current-password"
              maxlength="128"
              placeholder="请输入密码"
              :disabled="submitting"
              @input="errorMsg = ''"
            />
            <button
              type="button"
              class="pwd-wrap__toggle"
              :aria-label="showPassword ? '隐藏密码' : '显示密码'"
              @click="showPassword = !showPassword"
            >
              {{ showPassword ? '隐藏' : '显示' }}
            </button>
          </div>
        </label>

        <p v-if="errorMsg" class="auth-error" role="alert">{{ errorMsg }}</p>

        <button type="submit" class="btn btn--primary btn--block auth-submit" :disabled="submitting">
          {{ submitting ? '登录中…' : '登录' }}
        </button>
      </form>

      <p class="auth-switch">
        还没有账号？
        <RouterLink :to="registerLink">立即注册</RouterLink>
      </p>
    </section>
  </div>
</template>

<style scoped>
.auth-wrap {
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding: 28px 20px 64px;
}

.auth-card {
  width: 100%;
  max-width: 420px;
  padding: 28px 28px 24px;
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-lg);
}

.auth-card__head {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
  margin-bottom: 20px;
}

.auth-card__mark {
  width: 40px;
  height: 40px;
  border-radius: 14px;
  background: var(--grad-warm);
  box-shadow: 0 8px 18px rgba(255, 107, 129, 0.32);
  margin-bottom: 8px;
}

.auth-card__title {
  font-size: 21px;
  font-weight: 800;
  letter-spacing: -0.3px;
  line-height: 1.3;
}

.auth-card__sub {
  font-size: 13px;
  color: var(--ink-2);
  line-height: 1.6;
}

.auth-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.pwd-wrap {
  position: relative;
}

.pwd-wrap__input {
  padding-right: 58px;
}

.pwd-wrap__toggle {
  position: absolute;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  padding: 4px 8px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  font-size: 12px;
  font-weight: 700;
  color: var(--ink-2);
  cursor: pointer;
  transition:
    background 0.16s ease,
    color 0.16s ease;
}

.pwd-wrap__toggle:hover {
  background: rgba(255, 122, 92, 0.12);
  color: var(--coral-deep);
}

.auth-error {
  padding: 9px 12px;
  border-radius: var(--radius-sm);
  background: var(--danger-soft);
  color: var(--danger);
  font-size: 12.5px;
  font-weight: 600;
  line-height: 1.6;
  word-break: break-word;
}

.auth-submit {
  margin-top: 4px;
  padding: 11px 18px;
}

.auth-switch {
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
  text-align: center;
  font-size: 13px;
  color: var(--ink-2);
}

.auth-switch a {
  font-weight: 700;
}

@media (max-width: 480px) {
  .auth-wrap {
    padding: 16px 12px 48px;
  }
  .auth-card {
    padding: 22px 18px 20px;
  }
}
</style>
