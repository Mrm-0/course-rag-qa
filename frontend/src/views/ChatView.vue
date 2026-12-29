<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getErrorMessage } from '@/api/http'
import { useChatStream } from '@/composables/useChatStream'
import { useToast } from '@/composables/useToast'
import { useCourseStore } from '@/stores/course'
import { useConversationStore } from '@/stores/conversation'
import { useDocumentStore } from '@/stores/document'
import { formatRelativeTime } from '@/utils/format'
import type { ChatMessage } from '@/types'
import AppModal from '@/components/AppModal.vue'
import CourseSelector from '@/components/CourseSelector.vue'
import DocumentList from '@/components/DocumentList.vue'
import MessageBubble from '@/components/MessageBubble.vue'
import UploadPanel from '@/components/UploadPanel.vue'

const MAX_LEN = 2000
const SUGGESTIONS = [
  '这门课的核心概念有哪些？',
  '帮我梳理重点章节的知识框架',
  '总结一下常见考点与易错点',
]

const route = useRoute()
const router = useRouter()
const courseStore = useCourseStore()
const convStore = useConversationStore()
const docStore = useDocumentStore()
const toast = useToast()

const {
  conversationId,
  messages,
  streaming,
  loadingDetail,
  send,
  stop,
  resetChat,
  openConversation,
} = useChatStream()

const draft = ref('')
const listRef = ref<HTMLElement | null>(null)
const textareaRef = ref<HTMLTextAreaElement | null>(null)

const courseId = computed(() => courseStore.currentCourseId)
const course = computed(() => courseStore.currentCourse)
const canSend = computed(
  () => !!course.value && draft.value.trim().length > 0 && !streaming.value,
)

const uploadOpen = ref(false)
const uploadedCount = computed(() =>
  course.value ? docStore.docsOfCourse(course.value.id).length : 0,
)
const uploadedCountLabel = computed(() => {
  if (!course.value || !uploadedCount.value) return ''
  return `${uploadedCount.value}${docStore.hasMore(course.value.id) ? '+' : ''}`
})

function scrollToBottom(smooth = false): void {
  void nextTick(() => {
    const el = listRef.value
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: smooth ? 'smooth' : 'auto' })
  })
}

function resizeTextarea(): void {
  const el = textareaRef.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 160)}px`
}

async function loadConversations(): Promise<void> {
  const id = courseId.value
  if (id == null) return
  try {
    await convStore.fetchList(id)
  } catch (err) {
    console.warn('加载会话列表失败', err)
  }
}

async function loadMoreConversations(): Promise<void> {
  try {
    await convStore.loadMore()
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}

/** 重试建立 SSE 流之前失败的提问：移除失败的本地消息对后重新发送 */
function handleRetry(index: number): void {
  if (streaming.value) return
  const current = messages.value[index] as ChatMessage | undefined
  const prev = messages.value[index - 1] as ChatMessage | undefined
  const id = courseId.value
  if (!current?.retryable || !prev || prev.role !== 'user' || id == null) return
  const question = prev.content
  messages.value.splice(index - 1, 2)
  scrollToBottom()
  void send(question, id)
}

/** 编辑重试：移除失败的本地消息对，把原问题恢复到输入框聚焦编辑 */
function handleEdit(index: number): void {
  if (streaming.value) return
  const current = messages.value[index] as ChatMessage | undefined
  const prev = messages.value[index - 1] as ChatMessage | undefined
  const id = courseId.value
  if (!current?.retryable || !prev || prev.role !== 'user' || id == null) return
  messages.value.splice(index - 1, 2)
  draft.value = prev.content
  void nextTick(() => {
    resizeTextarea()
    textareaRef.value?.focus()
  })
}

function loadCourseDocs(id: number): void {
  docStore.fetchDocs(id).catch(() => {
    /* 侧栏数量与弹窗列表支持手动重试，不阻塞问答 */
  })
}

async function handleOpenConv(id: number): Promise<void> {
  if (streaming.value) stop()
  try {
    await openConversation(id)
    scrollToBottom()
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}

function newChat(): void {
  if (streaming.value) stop()
  resetChat()
  draft.value = ''
  if (route.query.conversation) void router.replace({ path: '/chat' })
  void nextTick(resizeTextarea)
}

async function applyRouteQuery(): Promise<void> {
  const courseParam = Number(route.query.course)
  const convParam = Number(route.query.conversation)
  if (
    Number.isInteger(courseParam) &&
    courseParam > 0 &&
    courseStore.courses.some((c) => c.id === courseParam)
  ) {
    courseStore.setCurrentCourse(courseParam)
  }
  if (Number.isInteger(convParam) && convParam > 0) {
    await handleOpenConv(convParam)
    if (route.query.conversation) void router.replace({ path: '/chat' })
  }
}

function onKeydown(e: KeyboardEvent): void {
  if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
    e.preventDefault()
    void handleSend()
  }
}

async function handleSend(): Promise<void> {
  const question = draft.value.trim()
  const id = courseId.value
  if (!question || id == null || streaming.value) return
  if (question.length > MAX_LEN) {
    toast.error(`问题不能超过 ${MAX_LEN} 个字符`)
    return
  }
  draft.value = ''
  void nextTick(resizeTextarea)
  scrollToBottom()
  await send(question, id)
}

function useSuggestion(text: string): void {
  draft.value = text
  void nextTick(() => {
    resizeTextarea()
    textareaRef.value?.focus()
  })
}

onMounted(async () => {
  try {
    await courseStore.fetchCourses()
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
  await applyRouteQuery()
  await loadConversations()
  if (courseId.value != null) loadCourseDocs(courseId.value)
  scrollToBottom()
})

onBeforeUnmount(() => {
  stop()
})

watch(
  () => route.query.conversation,
  (val, old) => {
    if (val && val !== old) void applyRouteQuery()
  },
)

watch(courseId, async (id, old) => {
  if (id === old) return
  uploadOpen.value = false
  if (streaming.value) stop()
  resetChat()
  draft.value = ''
  if (id != null) {
    loadCourseDocs(id)
    await loadConversations()
  }
})

watch(
  () => streaming.value,
  (now, before) => {
    if (before && !now) {
      scrollToBottom(true)
      if (conversationId.value != null && courseId.value != null) {
        convStore.fetchList(courseId.value).catch(() => {})
      }
    }
  },
)

watch(
  messages,
  () => {
    scrollToBottom()
  },
  { deep: true },
)

watch(loadingDetail, (v) => {
  if (!v) scrollToBottom()
})
</script>

<template>
  <div class="chat-wrap">
    <div class="chat">
      <!-- 左侧：课程 + 最近会话 -->
      <aside class="chat__side glass">
        <CourseSelector
          :model-value="courseStore.currentCourseId"
          :courses="courseStore.courses"
          @update:model-value="courseStore.setCurrentCourse($event)"
        />

        <button
          type="button"
          class="btn btn--ghost btn--block side-upload"
          :disabled="!course"
          @click="uploadOpen = true"
        >
          <span class="side-upload__icon" aria-hidden="true">↑</span>
          上传课程资料
          <span v-if="uploadedCount" class="tag tag--mint">{{ uploadedCountLabel }}</span>
        </button>

        <div class="side-block">
          <div class="side-head">
            <h2>最近会话</h2>
            <span v-if="course" class="tag">
              {{ convStore.list.length }}{{ convStore.hasMore ? '+' : '' }}
            </span>
          </div>
          <div v-if="convStore.loading && course && !convStore.list.length" class="side-state">
            <span class="spinner"></span>
          </div>
          <template v-else-if="course && convStore.list.length">
            <ul class="conv-list">
              <li v-for="c in convStore.list" :key="c.id">
                <button
                  type="button"
                  class="conv-item"
                  :class="{ 'is-active': c.id === conversationId }"
                  @click="handleOpenConv(c.id)"
                >
                  <span class="conv-item__title">{{ c.title || '未命名会话' }}</span>
                  <small>{{ formatRelativeTime(c.updated_at) }}</small>
                </button>
              </li>
            </ul>
            <button
              v-if="convStore.hasMore"
              type="button"
              class="conv-more"
              :disabled="convStore.loadingMore"
              @click="loadMoreConversations"
            >
              {{ convStore.loadingMore ? '加载中…' : '加载更多会话' }}
            </button>
          </template>
          <p v-else class="side-empty">
            {{ course ? '这个课程还没有会话，问第一个问题吧' : '请先选择课程' }}
          </p>
        </div>

        <button type="button" class="btn btn--ghost btn--block" @click="newChat">
          ＋ 新对话
        </button>
      </aside>

      <!-- 右侧：对话面板 -->
      <section class="chat__panel glass">
        <header class="chat__head">
          <div class="chat__heading">
            <h1 class="chat__title">{{ course ? course.name : '课程问答' }}</h1>
            <p class="chat__sub">
              {{
                course
                  ? `${conversationId ? `会话 #${conversationId}` : '新对话'} · 仅在《${course.name}》知识库内检索作答`
                  : '选择或创建一个课程后开始提问'
              }}
            </p>
          </div>
          <span v-if="streaming" class="tag tag--coral">生成中…</span>
        </header>

        <!-- 无课程 -->
        <div v-if="!course" class="chat__placeholder">
          <div v-if="courseStore.loading" class="chat__loading">
            <span class="spinner"></span><span>正在加载课程…</span>
          </div>
          <div v-else class="empty">
            <span class="empty__mark"></span>
            <p class="empty__title">
              {{ courseStore.courses.length ? '请选择一个课程' : '还没有课程' }}
            </p>
            <p class="empty__desc">
              课程是知识库单元：先在知识库中创建课程并上传资料，再按课程提问。
            </p>
            <RouterLink to="/kb" class="btn btn--primary">去知识库管理</RouterLink>
          </div>
        </div>

        <template v-else>
          <div ref="listRef" class="chat__list">
            <div v-if="loadingDetail" class="chat__loading">
              <span class="spinner"></span><span>正在加载会话…</span>
            </div>

            <template v-else-if="messages.length">
              <MessageBubble
                v-for="(m, i) in messages"
                :key="m.id ?? `local-${i}`"
                :message="m"
                :busy="streaming"
                @retry="handleRetry(i)"
                @edit="handleEdit(i)"
              />
            </template>

            <div v-else class="welcome">
              <span class="welcome__mark" aria-hidden="true">
                <span class="welcome__dot welcome__dot--a"></span>
                <span class="welcome__dot welcome__dot--b"></span>
                <svg class="welcome__icon" viewBox="0 0 32 32">
                  <g
                    fill="none"
                    stroke="#fff"
                    stroke-width="2.2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  >
                    <path
                      d="M16 10.4C13.6 8.6 11 8 8 8.4v13.2c3-.4 5.6.2 8 1.8 2.4-1.6 5-2.2 8-1.8V8.4c-3-.4-5.6.2-8 2Z"
                    />
                    <path d="M16 10.4v13" />
                  </g>
                  <path
                    d="M26 4.4l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8.8-2Z"
                    fill="#ffe7b0"
                  />
                </svg>
              </span>
              <h2>向《{{ course.name }}》提问</h2>
              <p>回答只依据该课程已入库的资料，并附上引用来源；资料不足时会直接说明。</p>
              <div class="welcome__chips">
                <button
                  v-for="s in SUGGESTIONS"
                  :key="s"
                  type="button"
                  class="chip"
                  @click="useSuggestion(s)"
                >
                  {{ s }}
                </button>
              </div>
              <button
                v-if="!uploadedCount"
                type="button"
                class="welcome__upload"
                @click="uploadOpen = true"
              >
                还没有资料？上传第一份课件
              </button>
            </div>
          </div>

          <footer class="composer">
            <div class="composer__box">
              <textarea
                ref="textareaRef"
                v-model="draft"
                class="composer__input"
                rows="1"
                :maxlength="MAX_LEN"
                :placeholder="`就《${course.name}》的内容提问，Enter 发送，Shift+Enter 换行`"
                aria-label="输入问题"
                @input="resizeTextarea"
                @keydown="onKeydown"
              ></textarea>
              <button
                v-if="streaming"
                type="button"
                class="btn btn--danger btn--sm composer__btn"
                @click="stop()"
              >
                ■ 停止
              </button>
              <button
                v-else
                type="button"
                class="btn btn--primary btn--sm composer__btn"
                :disabled="!canSend"
                @click="handleSend"
              >
                发送
              </button>
            </div>
            <p class="composer__foot">
              <span v-if="draft.length > MAX_LEN - 200">{{ draft.length }} / {{ MAX_LEN }}</span>
              <span>回答由 AI 依据课程资料生成，请结合原文核对</span>
            </p>
          </footer>
        </template>
      </section>
    </div>

    <AppModal
      v-if="uploadOpen && course"
      title="上传课程资料"
      :subtitle="`资料将归属到《${course.name}》，上传后自动解析、切分并向量化入库`"
      @close="uploadOpen = false"
    >
      <UploadPanel
        :key="`upload-${course.id}`"
        :course-id="course.id"
        :course-name="course.name"
        plain
      />
      <DocumentList :key="`docs-${course.id}`" :course-id="course.id" plain />
    </AppModal>
  </div>
</template>

<style scoped>
.chat-wrap {
  max-width: 1240px;
  margin: 0 auto;
  padding: 0 20px 28px;
}

.chat {
  display: grid;
  grid-template-columns: 284px minmax(0, 1fr);
  gap: 18px;
  height: calc(100vh - 136px);
  min-height: 560px;
  max-height: 920px;
}

/* ---------- 侧栏 ---------- */
.chat__side {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 16px;
  min-height: 0;
}

.side-upload {
  justify-content: flex-start;
  gap: 8px;
}

.side-upload__icon {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: var(--coral-soft);
  color: var(--coral-deep);
  font-size: 12px;
  font-weight: 800;
  line-height: 1;
  flex: none;
}

.side-upload .tag {
  margin-left: auto;
}

.side-block {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.side-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.side-head h2 {
  font-size: 13px;
  font-weight: 800;
  color: var(--ink);
}

.conv-list {
  list-style: none;
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-right: 2px;
}

.conv-item {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 8px 10px;
  border-radius: 12px;
  border: 1px solid transparent;
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition:
    background 0.16s ease,
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.conv-item:hover {
  background: rgba(255, 255, 255, 0.55);
}

.conv-item.is-active {
  background: #fff;
  border-color: rgba(255, 122, 92, 0.35);
  box-shadow: 0 4px 12px rgba(150, 110, 170, 0.12);
}

.conv-item__title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.conv-item small {
  font-size: 11px;
  color: var(--ink-3);
}

.conv-more {
  flex: none;
  margin-top: 8px;
  padding: 7px 10px;
  border-radius: 10px;
  border: 1px dashed rgba(255, 122, 92, 0.35);
  background: rgba(255, 255, 255, 0.45);
  font-size: 12px;
  font-weight: 700;
  color: var(--ink-2);
  cursor: pointer;
  transition:
    background 0.16s ease,
    color 0.16s ease,
    border-color 0.16s ease;
}

.conv-more:hover:not(:disabled) {
  background: #fff;
  color: var(--ink);
  border-color: rgba(255, 122, 92, 0.5);
}

.conv-more:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.side-empty {
  padding: 10px 4px;
  font-size: 12.5px;
  color: var(--ink-3);
  line-height: 1.6;
}

.side-state {
  display: flex;
  justify-content: center;
  padding: 20px;
}

/* ---------- 对话面板 ---------- */
.chat__panel {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
}

.chat__head {
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid var(--line);
}

.chat__heading {
  min-width: 0;
}

.chat__title {
  font-size: 17px;
  font-weight: 800;
  letter-spacing: -0.2px;
  line-height: 1.3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.chat__sub {
  margin-top: 2px;
  font-size: 12px;
  color: var(--ink-2);
}

.chat__placeholder {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.chat__loading {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 24px;
  font-size: 13px;
  color: var(--ink-2);
}

.chat__list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 20px 22px 10px;
}

.welcome {
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding: 20px 10px;
  text-align: center;
}

.welcome__mark {
  position: relative;
  width: 56px;
  height: 56px;
  display: grid;
  place-items: center;
  border-radius: 20px;
  background: var(--grad-warm);
  box-shadow:
    0 12px 26px rgba(255, 107, 129, 0.32),
    0 0 0 6px rgba(255, 122, 92, 0.08),
    inset 0 1px 0 rgba(255, 255, 255, 0.4);
  margin-bottom: 4px;
}

.welcome__mark::before {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: radial-gradient(circle at 30% 22%, rgba(255, 255, 255, 0.35), transparent 62%);
  pointer-events: none;
}

.welcome__icon {
  position: relative;
  width: 30px;
  height: 30px;
}

.welcome__dot {
  position: absolute;
  border-radius: 50%;
  pointer-events: none;
}

.welcome__dot--a {
  width: 8px;
  height: 8px;
  top: -6px;
  right: -4px;
  background: #ffd9a8;
  box-shadow: 0 2px 6px rgba(255, 107, 129, 0.3);
}

.welcome__dot--b {
  width: 5px;
  height: 5px;
  bottom: -5px;
  left: -3px;
  background: rgba(255, 255, 255, 0.92);
}

.welcome h2 {
  font-size: 19px;
  font-weight: 800;
  letter-spacing: -0.3px;
}

.welcome p {
  max-width: 400px;
  font-size: 13px;
  line-height: 1.7;
  color: var(--ink-2);
}

.welcome__chips {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
  margin-top: 10px;
}

.chip {
  padding: 7px 14px;
  border-radius: 99px;
  border: 1px solid var(--glass-border);
  background: rgba(255, 255, 255, 0.6);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-2);
  cursor: pointer;
  transition:
    background 0.16s ease,
    color 0.16s ease,
    border-color 0.16s ease,
    transform 0.16s ease;
}

.chip:hover {
  background: #fff;
  color: var(--ink);
  border-color: rgba(255, 122, 92, 0.4);
  transform: translateY(-1px);
}

.welcome__upload {
  margin-top: 2px;
  padding: 4px 10px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  font-size: 12.5px;
  font-weight: 700;
  color: var(--coral-deep);
  cursor: pointer;
  transition: background 0.16s ease;
}

.welcome__upload:hover {
  background: rgba(255, 122, 92, 0.1);
}

/* ---------- 输入区 ---------- */
.composer {
  flex: none;
  padding: 10px 18px 12px;
  border-top: 1px solid var(--line);
  background: rgba(255, 255, 255, 0.32);
}

.composer__box {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  padding: 8px 8px 8px 16px;
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.86);
  border: 1px solid var(--glass-border);
  box-shadow: 0 6px 18px rgba(150, 110, 170, 0.1);
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.composer__box:focus-within {
  border-color: rgba(255, 122, 92, 0.5);
  box-shadow:
    0 0 0 3px rgba(255, 122, 92, 0.12),
    0 6px 18px rgba(150, 110, 170, 0.1);
}

.composer__input {
  flex: 1;
  min-width: 0;
  max-height: 160px;
  padding: 6px 0;
  border: 0;
  outline: none;
  resize: none;
  background: transparent;
  font-size: 14px;
  line-height: 1.6;
  color: var(--ink);
}

.composer__input::placeholder {
  color: var(--ink-4);
}

.composer__btn {
  flex: none;
  height: 36px;
}

.composer__foot {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  padding: 6px 6px 0;
  font-size: 11.5px;
  color: var(--ink-3);
}

@media (max-width: 880px) {
  .chat-wrap {
    padding: 0 12px 24px;
  }
  .chat {
    grid-template-columns: 1fr;
    height: auto;
    max-height: none;
    min-height: 0;
  }
  .chat__side {
    padding: 14px;
  }
  .conv-list {
    max-height: 168px;
  }
  .chat__panel {
    min-height: 68vh;
  }
  .chat__list {
    padding: 16px 14px 8px;
    min-height: 280px;
  }
  .chat__head {
    padding: 14px 16px;
  }
  .composer {
    padding: 10px 12px 12px;
  }
}
</style>
