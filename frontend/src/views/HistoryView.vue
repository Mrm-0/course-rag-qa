<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getErrorMessage } from '@/api/http'
import { useToast } from '@/composables/useToast'
import { useCourseStore } from '@/stores/course'
import { useConversationStore } from '@/stores/conversation'
import { formatDateTime } from '@/utils/format'
import type { Conversation } from '@/types'
import AppModal from '@/components/AppModal.vue'
import MessageBubble from '@/components/MessageBubble.vue'

const route = useRoute()
const router = useRouter()
const courseStore = useCourseStore()
const convStore = useConversationStore()
const toast = useToast()
const { success, error } = toast

const filter = ref<number | null>(null)

const activeDetail = computed(() => convStore.active)

async function reload(): Promise<void> {
  try {
    await convStore.fetchList(filter.value)
  } catch (err) {
    error(getErrorMessage(err))
  }
}

onMounted(async () => {
  const queryId = Number(route.query.course_id)
  if (Number.isInteger(queryId) && queryId > 0) filter.value = queryId
  try {
    await courseStore.fetchCourses()
  } catch (err) {
    error(getErrorMessage(err))
  }
  // 筛选参数对应的课程已不存在时回退为全部课程
  if (filter.value != null && !courseStore.courses.some((c) => c.id === filter.value)) {
    filter.value = null
  }
  await reload()
})

function setFilter(id: number | null): void {
  if (filter.value === id) return
  filter.value = id
  void router.replace({
    path: '/history',
    query: id == null ? {} : { course_id: String(id) },
  })
  void reload()
}

async function loadMore(): Promise<void> {
  try {
    await convStore.loadMore()
  } catch (err) {
    error(getErrorMessage(err))
  }
}

/* ---------- 查看详情 ---------- */
const detailId = ref<number | null>(null)

async function openDetail(c: Conversation): Promise<void> {
  detailId.value = c.id
  try {
    await convStore.fetchDetail(c.id)
  } catch (err) {
    error(getErrorMessage(err))
    detailId.value = null
  }
}

function closeDetail(): void {
  detailId.value = null
  convStore.clearDetail()
}

/* ---------- 删除 ---------- */
const deleting = ref<Conversation | null>(null)
const deleteBusy = ref(false)

async function confirmDelete(): Promise<void> {
  if (!deleting.value) return
  deleteBusy.value = true
  try {
    const id = deleting.value.id
    await convStore.remove(id)
    if (detailId.value === id) closeDetail()
    success('会话已删除')
    deleting.value = null
  } catch (err) {
    error(getErrorMessage(err))
  } finally {
    deleteBusy.value = false
  }
}

function continueChat(c: Conversation): void {
  courseStore.setCurrentCourse(c.course_id)
  void router.push({
    path: '/chat',
    query: { conversation: String(c.id), course: String(c.course_id) },
  })
}
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">历史记录</h1>
        <p class="page-sub">查看历史问答与引用来源，或重新打开会话继续追问</p>
      </div>
      <button
        type="button"
        class="btn btn--ghost"
        :disabled="convStore.loading"
        @click="reload"
      >
        刷新
      </button>
    </div>

    <!-- 课程筛选 -->
    <div class="filters" role="tablist" aria-label="按课程筛选会话">
      <button
        type="button"
        class="filter-pill"
        :class="{ 'is-active': filter === null }"
        @click="setFilter(null)"
      >
        全部课程
      </button>
      <button
        v-for="c in courseStore.courses"
        :key="c.id"
        type="button"
        class="filter-pill"
        :class="{ 'is-active': filter === c.id }"
        @click="setFilter(c.id)"
      >
        {{ c.name }}
      </button>
    </div>

    <section class="history glass">
      <div v-if="convStore.loading && !convStore.list.length" class="history__state">
        <span class="spinner"></span><span>正在加载会话…</span>
      </div>

      <div v-else-if="!convStore.list.length" class="empty">
        <span class="empty__mark"></span>
        <p class="empty__title">
          {{ filter == null ? '暂无历史会话' : '该课程暂无历史会话' }}
        </p>
        <p class="empty__desc">
          {{
            filter == null
              ? '去问答页向课程资料提问，会话会自动保存在这里。'
              : '切换到其他课程查看，或去问答页向这门课提第一个问题。'
          }}
        </p>
        <RouterLink to="/chat" class="btn btn--primary">去提问</RouterLink>
      </div>

      <ul v-else class="conv-rows">
        <li v-for="c in convStore.list" :key="c.id" class="conv-row">
          <button type="button" class="conv-row__main" @click="openDetail(c)">
            <span class="conv-row__title">{{ c.title || '未命名会话' }}</span>
            <span class="conv-row__meta">
              <span class="tag">{{ courseStore.courseName(c.course_id) }}</span>
              <small>更新于 {{ formatDateTime(c.updated_at) }}</small>
            </span>
          </button>
          <div class="conv-row__actions">
            <button type="button" class="btn btn--ghost btn--sm" @click="openDetail(c)">
              查看
            </button>
            <button type="button" class="btn btn--ghost btn--sm" @click="continueChat(c)">
              继续对话
            </button>
            <button type="button" class="btn btn--danger btn--sm" @click="deleting = c">
              删除
            </button>
          </div>
        </li>
      </ul>

      <div
        v-if="!convStore.loading && convStore.list.length && convStore.hasMore"
        class="history__more"
      >
        <button
          type="button"
          class="btn btn--ghost btn--sm"
          :disabled="convStore.loadingMore"
          @click="loadMore"
        >
          {{ convStore.loadingMore ? '加载中…' : '加载更多会话' }}
        </button>
      </div>
    </section>

    <!-- 会话详情 -->
    <AppModal
      v-if="detailId !== null"
      :title="activeDetail?.title || '会话详情'"
      :subtitle="
        activeDetail
          ? `《${courseStore.courseName(activeDetail.course_id)}》 · 更新于 ${formatDateTime(activeDetail.updated_at)}`
          : '正在加载会话…'
      "
      wide
      @close="closeDetail"
    >
      <div class="detail-body">
        <div v-if="convStore.detailLoading" class="history__state">
          <span class="spinner"></span><span>正在加载消息…</span>
        </div>
        <template v-else-if="activeDetail">
          <MessageBubble v-for="m in activeDetail.messages" :key="m.id" :message="m" />
          <p v-if="!activeDetail.messages.length" class="detail-empty">该会话没有消息记录</p>
        </template>
      </div>
      <template v-if="activeDetail" #footer>
        <button type="button" class="btn btn--ghost" @click="closeDetail">关闭</button>
        <button type="button" class="btn btn--primary" @click="continueChat(activeDetail)">
          继续追问
        </button>
      </template>
    </AppModal>

    <!-- 删除确认 -->
    <AppModal
      v-if="deleting"
      title="删除会话"
      :subtitle="`确定删除会话「${deleting.title || '未命名会话'}」吗？`"
      @close="deleting = null"
    >
      <p class="confirm-text">
        将删除该会话下的全部消息；<strong>不影响课程与已入库的文档</strong>。
      </p>
      <div class="form-actions">
        <button type="button" class="btn btn--ghost" @click="deleting = null">取消</button>
        <button
          type="button"
          class="btn btn--danger"
          :disabled="deleteBusy"
          @click="confirmDelete"
        >
          {{ deleteBusy ? '删除中…' : '确认删除' }}
        </button>
      </div>
    </AppModal>
  </div>
</template>

<style scoped>
.filters {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 14px;
}

.filter-pill {
  padding: 7px 15px;
  border-radius: 99px;
  border: 1px solid var(--glass-border);
  background: rgba(255, 255, 255, 0.5);
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink-2);
  cursor: pointer;
  transition:
    background 0.16s ease,
    color 0.16s ease,
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.filter-pill:hover {
  background: rgba(255, 255, 255, 0.85);
  color: var(--ink);
}

.filter-pill.is-active {
  background: var(--grad-warm);
  border-color: transparent;
  color: #fff;
  box-shadow: 0 6px 14px rgba(255, 107, 129, 0.3);
}

.history {
  padding: 6px 20px;
}

.history__state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 40px 16px;
  font-size: 13px;
  color: var(--ink-2);
}

.conv-rows {
  list-style: none;
}

.history__more {
  display: flex;
  justify-content: center;
  padding: 12px 0 12px;
  border-top: 1px solid var(--line);
}

.conv-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
  border-top: 1px solid var(--line);
}

.conv-row:first-child {
  border-top: 0;
}

.conv-row__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 5px;
  padding: 6px 8px;
  margin-left: -8px;
  border: 0;
  border-radius: 12px;
  background: transparent;
  text-align: left;
  cursor: pointer;
  transition: background 0.16s ease;
}

.conv-row__main:hover {
  background: rgba(255, 255, 255, 0.55);
}

.conv-row__title {
  max-width: 100%;
  font-size: 14px;
  font-weight: 700;
  color: var(--ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.conv-row__meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 8px;
}

.conv-row__meta small {
  font-size: 11.5px;
  color: var(--ink-3);
}

.conv-row__actions {
  flex: none;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.detail-body {
  display: flex;
  flex-direction: column;
  min-height: 120px;
}

.detail-body :deep(.msg:last-child) {
  margin-bottom: 0;
}

.detail-empty {
  padding: 26px 0;
  text-align: center;
  font-size: 13px;
  color: var(--ink-3);
}

.confirm-text {
  font-size: 13.5px;
  line-height: 1.75;
  color: var(--ink-2);
}

.confirm-text strong {
  color: var(--ink);
  font-weight: 800;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 16px;
}

@media (max-width: 720px) {
  .history {
    padding: 4px 14px;
  }
  .conv-row {
    flex-direction: column;
    align-items: stretch;
    gap: 6px;
  }
  .conv-row__actions {
    justify-content: flex-end;
  }
}
</style>
