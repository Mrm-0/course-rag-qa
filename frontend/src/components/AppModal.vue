<script setup lang="ts">
import { onBeforeUnmount, onMounted } from 'vue'

defineProps<{
  title: string
  subtitle?: string
  wide?: boolean
}>()

const emit = defineEmits<{ close: [] }>()

function onKeydown(e: KeyboardEvent): void {
  if (e.key === 'Escape') emit('close')
}

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <Teleport to="body">
    <Transition name="modal" appear>
      <div class="modal" role="dialog" aria-modal="true" :aria-label="title" @mousedown.self="emit('close')">
        <div class="modal__card glass glass--strong" :class="{ 'modal__card--wide': wide }">
          <header class="modal__head">
            <div class="modal__heading">
              <h2 class="modal__title">{{ title }}</h2>
              <p v-if="subtitle" class="modal__sub">{{ subtitle }}</p>
            </div>
            <button type="button" class="modal__close" aria-label="关闭" @click="emit('close')">×</button>
          </header>

          <div class="modal__body">
            <slot />
          </div>

          <footer v-if="$slots.footer" class="modal__foot">
            <slot name="footer" />
          </footer>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.modal {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(58, 42, 69, 0.32);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
}

.modal__card {
  width: 100%;
  max-width: 460px;
  max-height: calc(100vh - 48px);
  display: flex;
  flex-direction: column;
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-lg);
  padding: 22px 24px 20px;
}

.modal__card--wide {
  max-width: 760px;
}

.modal__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
  flex: none;
}

.modal__title {
  font-size: 18px;
  font-weight: 800;
  letter-spacing: -0.3px;
  line-height: 1.35;
}

.modal__sub {
  margin-top: 3px;
  font-size: 12.5px;
  color: var(--ink-2);
}

.modal__close {
  flex: none;
  width: 30px;
  height: 30px;
  border-radius: 50%;
  border: 1px solid var(--glass-border);
  background: rgba(255, 255, 255, 0.7);
  color: var(--ink-2);
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
  transition:
    background 0.16s ease,
    color 0.16s ease;
}

.modal__close:hover {
  background: #fff;
  color: var(--ink);
}

.modal__body {
  overflow-y: auto;
  min-height: 0;
  font-size: 14px;
  color: var(--ink);
}

.modal__foot {
  flex: none;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 18px;
  padding-top: 14px;
  border-top: 1px solid var(--line);
}

.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}
.modal-enter-active .modal__card,
.modal-leave-active .modal__card {
  transition:
    transform 0.2s ease,
    opacity 0.2s ease;
}
.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}
.modal-enter-from .modal__card,
.modal-leave-to .modal__card {
  transform: translateY(12px) scale(0.98);
  opacity: 0;
}
</style>
