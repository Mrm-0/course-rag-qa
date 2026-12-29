<script setup lang="ts">
import { computed, nextTick, ref } from 'vue'
import type { ChatMessage } from '@/types'
import { formatDateTime } from '@/utils/format'
import { renderAssistantMarkdown } from '@/utils/markdown'
import SourceList from './SourceList.vue'

const props = defineProps<{ message: ChatMessage; busy?: boolean }>()
const emit = defineEmits<{ retry: []; edit: [] }>()

const rootRef = ref<HTMLElement | null>(null)
const activeCite = ref<number | null>(null)

const sourceIndexes = computed(() => (props.message.sources ?? []).map((s) => s.index))
const html = computed(() =>
  props.message.role === 'assistant'
    ? renderAssistantMarkdown(props.message.content, sourceIndexes.value)
    : '',
)
const isPending = computed(() => !!props.message.pending && !props.message.content)

const retryHint = computed(() => {
  const status = props.message.errorStatus
  if (status === 502) return '知识库检索失败，本次提问未写入会话记录，可直接重试或编辑后重新发送。'
  if (status === 403 || status === 404) {
    return '请确认课程或会话是否存在且属于当前账号，可编辑问题后重新发送。'
  }
  if (status === 422) return '问题内容未通过校验，请编辑后重新发送。'
  if (status === 0) return '网络异常或请求超时，请确认后端服务可用后重试。'
  return '本次提问未写入会话记录，可直接重试，或编辑问题后重新发送。'
})

function onBodyClick(e: MouseEvent): void {
  const target = (e.target as HTMLElement).closest('sup.cite') as HTMLElement | null
  if (!target) return
  const idx = Number(target.dataset.index)
  if (!Number.isFinite(idx)) return

  activeCite.value = activeCite.value === idx ? null : idx
  if (activeCite.value != null) {
    const index = activeCite.value
    nextTick(() => {
      rootRef.value
        ?.querySelector(`[data-source-index="${index}"]`)
        ?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
    })
  }
}
</script>

<template>
  <div
    ref="rootRef"
    class="msg"
    :class="message.role === 'user' ? 'msg--user' : 'msg--assistant'"
  >
    <span v-if="message.role === 'assistant'" class="msg__avatar" aria-hidden="true"></span>

    <div class="msg__main">
      <div class="msg__bubble">
        <template v-if="message.role === 'user'">
          <p class="msg__user-text">{{ message.content }}</p>
        </template>

        <template v-else>
          <div v-if="isPending" class="msg__typing" aria-label="正在生成回答">
            <i></i><i></i><i></i>
          </div>
          <div v-else-if="message.content" class="md-body" v-html="html" @click="onBodyClick"></div>
          <p v-if="message.error" class="msg__note" :class="{ 'msg__note--error': !message.stopped }">
            {{ message.error }}
          </p>
          <template v-if="message.retryable">
            <p class="msg__hint">{{ retryHint }}</p>
            <div class="msg__actions">
              <button
                type="button"
                class="msg__retry"
                :disabled="busy"
                @click="emit('retry')"
              >
                {{ busy ? '重试中…' : '重试' }}
              </button>
              <button
                type="button"
                class="msg__retry msg__retry--ghost"
                :disabled="busy"
                @click="emit('edit')"
              >
                编辑问题
              </button>
            </div>
          </template>
        </template>
      </div>

      <div
        v-if="message.role === 'assistant' && message.sources && message.sources.length"
        class="msg__sources"
      >
        <SourceList :sources="message.sources" :active="activeCite" />
      </div>

      <p v-if="message.role === 'user' && message.created_at" class="msg__time">
        {{ formatDateTime(message.created_at) }}
      </p>
    </div>
  </div>
</template>

<style scoped>
.msg {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
}

.msg--user {
  justify-content: flex-end;
}

.msg--user .msg__main {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  max-width: 82%;
}

.msg--assistant .msg__main {
  flex: 1;
  min-width: 0;
  max-width: 100%;
}

.msg__avatar {
  flex: none;
  width: 30px;
  height: 30px;
  margin-top: 2px;
  border-radius: 11px;
  background: var(--grad-warm);
  box-shadow: 0 4px 10px rgba(255, 107, 129, 0.3);
  position: relative;
}

.msg__avatar::after {
  content: '';
  position: absolute;
  inset: 9px;
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.92);
}

.msg__bubble {
  min-width: 0;
  max-width: 100%;
}

.msg--user .msg__bubble {
  padding: 10px 16px;
  border-radius: 20px 20px 6px 20px;
  background: var(--grad-warm);
  color: #fff;
  box-shadow: 0 8px 20px rgba(255, 107, 129, 0.28);
}

.msg__user-text {
  font-size: 14px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}

.msg--assistant .msg__bubble {
  display: inline-block;
  padding: 12px 16px;
  border-radius: 20px 20px 20px 6px;
  background: rgba(255, 255, 255, 0.8);
  border: 1px solid rgba(255, 255, 255, 0.92);
  box-shadow: 0 8px 22px rgba(150, 110, 170, 0.12);
}

.msg__typing {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 2px;
}

.msg__typing i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--coral);
  opacity: 0.4;
  animation: typing 1.1s ease-in-out infinite;
}

.msg__typing i:nth-child(2) {
  animation-delay: 0.16s;
}
.msg__typing i:nth-child(3) {
  animation-delay: 0.32s;
}

@keyframes typing {
  0%,
  60%,
  100% {
    transform: translateY(0);
    opacity: 0.35;
  }
  30% {
    transform: translateY(-4px);
    opacity: 1;
  }
}

.msg__note {
  margin-top: 6px;
  font-size: 12px;
  color: var(--ink-2);
  line-height: 1.6;
}

.msg__note:first-child {
  margin-top: 0;
}

.msg__note--error {
  color: var(--danger);
}

.msg__hint {
  margin-top: 4px;
  font-size: 11.5px;
  line-height: 1.6;
  color: var(--ink-3);
}

.msg__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.msg__retry {
  padding: 4px 12px;
  border-radius: 99px;
  border: 1px solid rgba(255, 122, 92, 0.45);
  background: rgba(255, 255, 255, 0.72);
  font-size: 12px;
  font-weight: 700;
  color: var(--coral-deep);
  cursor: pointer;
  transition:
    background 0.16s ease,
    color 0.16s ease,
    opacity 0.16s ease;
}

.msg__retry:hover:not(:disabled) {
  background: var(--coral);
  border-color: transparent;
  color: #fff;
}

.msg__retry--ghost {
  border-color: var(--glass-border);
  color: var(--ink-2);
}

.msg__retry--ghost:hover:not(:disabled) {
  background: #fff;
  border-color: rgba(255, 122, 92, 0.4);
  color: var(--ink);
}

.msg__retry:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.msg__sources {
  max-width: 640px;
}

.msg__time {
  margin-top: 5px;
  font-size: 11px;
  color: var(--ink-3);
}

@media (max-width: 640px) {
  .msg--user .msg__main {
    max-width: 92%;
  }
}
</style>
