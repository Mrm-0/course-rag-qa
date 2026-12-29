<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useToast } from '@/composables/useToast'
import { useAuthStore } from '@/stores/auth'

const { toasts, dismiss, info } = useToast()
const auth = useAuthStore()
const route = useRoute()
const router = useRouter()

const userInitial = computed(() => (auth.user?.username ?? '?').slice(0, 1).toUpperCase())

function handleLogout(): void {
  auth.logout()
  info('已退出登录')
  if (route.meta.requiresAuth) {
    void router.replace({ name: 'login' })
  }
}
</script>

<template>
  <div class="app">
    <header class="topbar">
      <div class="topbar__inner glass">
        <RouterLink to="/chat" class="brand" aria-label="知问 · 课程知识库问答">
          <span class="brand__mark" aria-hidden="true">
            <svg class="brand__icon" viewBox="0 0 32 32">
              <g
                fill="none"
                stroke="#fff"
                stroke-width="2.4"
                stroke-linecap="round"
                stroke-linejoin="round"
              >
                <path
                  d="M16 10.4C13.6 8.6 11 8 8 8.4v13.2c3-.4 5.6.2 8 1.8 2.4-1.6 5-2.2 8-1.8V8.4c-3-.4-5.6.2-8 2Z"
                />
                <path d="M16 10.4v13" />
              </g>
              <path d="M26 4.4l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8.8-2Z" fill="#ffe7b0" />
            </svg>
          </span>
          <span class="brand__text">知问<small>课程知识库</small></span>
        </RouterLink>

        <template v-if="auth.isAuthenticated">
          <nav class="nav" aria-label="主导航">
            <RouterLink to="/chat" class="nav__item">问答</RouterLink>
            <RouterLink to="/kb" class="nav__item">知识库</RouterLink>
            <RouterLink to="/history" class="nav__item">历史记录</RouterLink>
          </nav>

          <span class="topbar__hint">基于课程资料作答 · 附引用来源</span>

          <div class="userbox">
            <span class="userbox__avatar" aria-hidden="true">{{ userInitial }}</span>
            <span class="userbox__name" :title="auth.user?.username">{{ auth.user?.username ?? '已登录' }}</span>
            <button type="button" class="userbox__logout" @click="handleLogout">退出登录</button>
          </div>
        </template>

        <div v-else class="guestbox">
          <RouterLink :to="{ name: 'login' }" class="nav__item guestbox__item">登录</RouterLink>
          <RouterLink :to="{ name: 'register' }" class="btn btn--primary btn--sm">注册</RouterLink>
        </div>
      </div>
    </header>

    <main class="app__main">
      <RouterView />
    </main>

    <div class="toast-stack" aria-live="polite">
      <TransitionGroup name="toast">
        <button
          v-for="t in toasts"
          :key="t.id"
          type="button"
          class="toast"
          :class="`toast--${t.type}`"
          @click="dismiss(t.id)"
        >
          {{ t.message }}
        </button>
      </TransitionGroup>
    </div>
  </div>
</template>

<style scoped>
.app {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
}

.topbar {
  position: sticky;
  top: 12px;
  z-index: 30;
  padding: 0 20px;
  margin-bottom: 22px;
}

.topbar__inner {
  max-width: 1160px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 9px 16px 9px 14px;
  border-radius: 99px;
  box-shadow: var(--shadow-sm);
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  color: var(--ink);
  flex: none;
}

.brand__mark {
  position: relative;
  width: 28px;
  height: 28px;
  display: grid;
  place-items: center;
  border-radius: 10px;
  background: var(--grad-warm);
  box-shadow:
    0 5px 12px rgba(255, 107, 129, 0.35),
    inset 0 1px 0 rgba(255, 255, 255, 0.35);
  overflow: hidden;
  flex: none;
}

.brand__mark::after {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(circle at 30% 22%, rgba(255, 255, 255, 0.35), transparent 62%);
  pointer-events: none;
}

.brand__icon {
  position: relative;
  z-index: 1;
  width: 17px;
  height: 17px;
}

.brand__text {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  font-size: 16px;
  font-weight: 800;
  letter-spacing: -0.3px;
}

.brand__text small {
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-3);
  letter-spacing: 0;
}

.nav {
  display: flex;
  gap: 2px;
  padding: 3px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.5);
  border: 1px solid rgba(255, 255, 255, 0.75);
  margin-left: auto;
}

.nav__item {
  padding: 6px 16px;
  border-radius: 99px;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink-2);
  white-space: nowrap;
  transition:
    background 0.16s ease,
    color 0.16s ease,
    box-shadow 0.16s ease;
}

.nav__item:hover {
  color: var(--ink);
}

.nav__item.router-link-active {
  background: #fff;
  color: var(--ink);
  font-weight: 800;
  box-shadow: 0 2px 8px rgba(150, 110, 160, 0.2);
}

.topbar__hint {
  font-size: 12px;
  color: var(--ink-3);
  white-space: nowrap;
}

.userbox {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: none;
  padding-left: 10px;
  border-left: 1px solid var(--line);
}

.userbox__avatar {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--grad-warm);
  color: #fff;
  font-size: 12px;
  font-weight: 800;
  flex: none;
}

.userbox__name {
  max-width: 116px;
  font-size: 13px;
  font-weight: 700;
  color: var(--ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.userbox__logout {
  padding: 4px 10px;
  border: 1px solid var(--glass-border);
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.62);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink-2);
  white-space: nowrap;
  cursor: pointer;
  transition:
    background 0.16s ease,
    color 0.16s ease,
    border-color 0.16s ease;
}

.userbox__logout:hover {
  background: #fff;
  color: var(--danger);
  border-color: rgba(229, 72, 77, 0.3);
}

.guestbox {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: 6px;
}

.guestbox__item {
  font-weight: 700;
}

.app__main {
  flex: 1;
  width: 100%;
}

/* Toast */
.toast-stack {
  position: fixed;
  left: 50%;
  bottom: 26px;
  transform: translateX(-50%);
  z-index: 100;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  width: max-content;
  max-width: calc(100vw - 32px);
  pointer-events: none;
}

.toast {
  pointer-events: auto;
  border: 0;
  cursor: pointer;
  max-width: 100%;
  padding: 11px 20px;
  border-radius: 99px;
  background: rgba(58, 42, 69, 0.92);
  color: #fff;
  font-size: 13px;
  font-weight: 600;
  line-height: 1.5;
  text-align: center;
  box-shadow: 0 16px 36px -8px rgba(58, 42, 69, 0.4);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
}

.toast--success {
  background: rgba(20, 120, 104, 0.94);
}

.toast--error {
  background: rgba(196, 55, 60, 0.95);
}

.toast-enter-active,
.toast-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.2s ease;
}
.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(10px);
}

@media (max-width: 720px) {
  .topbar {
    top: 8px;
    padding: 0 12px;
    margin-bottom: 16px;
  }
  .topbar__inner {
    flex-wrap: wrap;
    border-radius: 22px;
    gap: 8px 10px;
    padding: 10px 12px;
  }
  .topbar__hint {
    display: none;
  }
  .nav {
    margin-left: auto;
  }
  .nav__item {
    padding: 5px 12px;
  }
  .userbox {
    padding-left: 8px;
    gap: 6px;
  }
  .userbox__name {
    max-width: 72px;
  }
}
</style>
