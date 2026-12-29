<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { getDocument } from '@/api/document'
import { getErrorMessage } from '@/api/http'
import { useDocumentStore } from '@/stores/document'
import { useToast } from '@/composables/useToast'
import { formatDateTime, formatFileSize } from '@/utils/format'
import { isPreviewableType, openDocumentFile } from '@/utils/documentFile'
import type { DocumentOut } from '@/types'
import AppModal from '@/components/AppModal.vue'

const props = defineProps<{
  courseId: number
  /** 嵌入弹窗等场景时去掉外层玻璃卡片样式 */
  plain?: boolean
}>()

const docStore = useDocumentStore()
const toast = useToast()

const docs = computed(() => docStore.docsOfCourse(props.courseId))
const loading = computed(() => docStore.isLoading(props.courseId))
const loadingMore = computed(() => docStore.isLoadingMore(props.courseId))
const hasMore = computed(() => docStore.hasMore(props.courseId))
const loadError = computed(() => docStore.errorOfCourse(props.courseId))

const deleting = ref<DocumentOut | null>(null)
const deleteBusy = ref(false)
const fileBusyId = ref<number | null>(null)

const detailId = ref<number | null>(null)
const detailDoc = ref<DocumentOut | null>(null)
const detailLoading = ref(false)
const detailError = ref('')
let detailSeq = 0

function resetDetail(): void {
  detailSeq++
  detailId.value = null
  detailDoc.value = null
  detailError.value = ''
  detailLoading.value = false
}

async function refresh(): Promise<void> {
  try {
    await docStore.fetchDocs(props.courseId)
  } catch {
    /* 错误信息已写入 store，由页面内联错误态展示 */
  }
}

async function handleLoadMore(): Promise<void> {
  try {
    await docStore.loadMoreDocs(props.courseId)
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}

onMounted(() => {
  void refresh()
})

const hasBusyDocs = computed(() =>
  docs.value.some((d) => d.status === 'processing' || d.status === 'pending'),
)
let busyTimer: number | null = null

function stopBusyPolling(): void {
  if (busyTimer !== null) {
    window.clearInterval(busyTimer)
    busyTimer = null
  }
}

/** 存在后台处理中的文档时定时刷新其状态，状态稳定后自动停止 */
function startBusyPolling(): void {
  if (busyTimer !== null) return
  busyTimer = window.setInterval(() => {
    if (!hasBusyDocs.value) {
      stopBusyPolling()
      return
    }
    for (const doc of docs.value) {
      if (doc.status === 'processing' || doc.status === 'pending') {
        void docStore.refreshDoc(props.courseId, doc.id)
      }
    }
  }, 2000)
}

watch(
  hasBusyDocs,
  (busy) => {
    if (busy) startBusyPolling()
    else stopBusyPolling()
  },
  { immediate: true },
)

onBeforeUnmount(stopBusyPolling)

watch(
  () => props.courseId,
  (id, old) => {
    if (id === old) return
    deleting.value = null
    resetDetail()
    void refresh()
  },
)

function statusLabel(status: DocumentOut['status']): string {
  if (status === 'ready') return '已入库'
  if (status === 'failed') return '入库失败'
  if (status === 'processing') return '处理中'
  return '待处理'
}

function statusClass(status: DocumentOut['status']): string {
  if (status === 'ready') return 'tag--mint'
  if (status === 'failed') return 'tag--danger'
  return 'tag--coral'
}

function isBusy(doc: DocumentOut): boolean {
  return doc.status === 'processing' || doc.status === 'pending'
}

function fileActionLabel(fileType: string): string {
  return isPreviewableType(fileType) ? '查看原文' : '下载原文'
}

/** 携带令牌获取原文：PDF/TXT/Markdown 新标签预览，DOCX/PPTX 触发下载 */
async function handleOpenFile(doc: Pick<DocumentOut, 'id' | 'file_type' | 'filename'>): Promise<void> {
  if (fileBusyId.value != null) return
  fileBusyId.value = doc.id
  try {
    await openDocumentFile(doc.id, doc.file_type, doc.filename)
  } catch (err) {
    toast.error(getErrorMessage(err))
  } finally {
    fileBusyId.value = null
  }
}

async function loadDetail(id: number): Promise<void> {
  const seq = ++detailSeq
  detailLoading.value = true
  detailError.value = ''
  detailDoc.value = null
  try {
    const doc = await getDocument(id)
    if (seq === detailSeq) detailDoc.value = doc
  } catch (err) {
    if (seq === detailSeq) detailError.value = getErrorMessage(err)
  } finally {
    if (seq === detailSeq) detailLoading.value = false
  }
}

function openDetail(doc: DocumentOut): void {
  detailId.value = doc.id
  void loadDetail(doc.id)
}

function retryDetail(): void {
  if (detailId.value != null) void loadDetail(detailId.value)
}

function closeDetail(): void {
  resetDetail()
}

async function handleReindex(doc: DocumentOut): Promise<void> {
  if (isBusy(doc)) return
  try {
    const updated = await docStore.reindex(props.courseId, doc)
    let finalDoc = updated
    if (updated.status === 'processing' || updated.status === 'pending') {
      toast.info(`《${updated.filename}》已开始重建索引，正在后台处理…`)
      finalDoc = await docStore.waitForProcessing(props.courseId, updated.id)
    }
    if (finalDoc.status === 'ready') {
      toast.success(`《${finalDoc.filename}》索引已重建，共 ${finalDoc.chunk_count} 个切片`)
    } else if (finalDoc.status === 'failed') {
      toast.error(finalDoc.error_message || '重建索引失败')
    } else {
      toast.info(`《${finalDoc.filename}》仍在后台处理中，请稍后刷新查看`)
    }
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}

async function confirmDelete(): Promise<void> {
  if (!deleting.value) return
  deleteBusy.value = true
  const target = deleting.value
  try {
    await docStore.remove(props.courseId, target)
    if (detailId.value === target.id) resetDetail()
    toast.success(`文档《${target.filename}》已删除，相关向量已清理`)
    deleting.value = null
  } catch (err) {
    toast.error(getErrorMessage(err))
  } finally {
    deleteBusy.value = false
  }
}
</script>

<template>
  <div class="docs-root">
    <section
      class="docs"
      :class="plain ? 'docs--plain' : 'glass'"
      :aria-label="`课程 #${courseId} 的文档列表`"
    >
      <header class="docs__head">
        <div class="docs__heading">
          <h2 class="docs__title">文档列表</h2>
          <span class="tag">{{ docs.length }}{{ hasMore ? '+' : '' }} 份</span>
        </div>
        <button
          type="button"
          class="btn btn--ghost btn--sm"
          :disabled="loading"
          @click="refresh"
        >
          {{ loading ? '刷新中…' : '刷新' }}
        </button>
      </header>

      <div v-if="loading && !docs.length" class="docs__state">
        <span class="spinner"></span><span>正在加载文档…</span>
      </div>

      <div v-else-if="loadError && !docs.length" class="docs__state docs__state--error">
        <span>{{ loadError }}</span>
        <button type="button" class="btn btn--ghost btn--sm" @click="refresh">重试</button>
      </div>

      <div v-else-if="!docs.length" class="docs__empty">
        <p class="docs__empty-title">还没有上传文档</p>
        <p class="docs__empty-desc">
          上传 .pdf / .docx / .pptx / .md / .markdown / .txt 资料后，会自动解析并建立向量索引。
        </p>
      </div>

      <template v-else>
        <ul class="doc-rows">
          <li v-for="doc in docs" :key="doc.id" class="doc-row">
            <div class="doc-row__main">
              <div class="doc-row__title">
                <button
                  type="button"
                  class="doc-row__name"
                  title="查看文档详情"
                  @click="openDetail(doc)"
                >
                  {{ doc.filename }}
                </button>
                <span class="tag" :class="statusClass(doc.status)">{{ statusLabel(doc.status) }}</span>
              </div>
              <p class="doc-row__meta">
                {{ doc.file_type }} · {{ formatFileSize(doc.file_size) }} ·
                {{ doc.chunk_count }} 个切片 · {{ formatDateTime(doc.created_at) }}
              </p>
              <p v-if="doc.status === 'failed' && doc.error_message" class="doc-row__error">
                {{ doc.error_message }}
              </p>
            </div>
            <div class="doc-row__actions">
              <button
                type="button"
                class="btn btn--ghost btn--sm"
                :disabled="fileBusyId === doc.id"
                @click="handleOpenFile(doc)"
              >
                {{ fileBusyId === doc.id ? '获取中…' : fileActionLabel(doc.file_type) }}
              </button>
              <button
                type="button"
                class="btn btn--ghost btn--sm"
                @click="openDetail(doc)"
              >
                详情
              </button>
              <button
                type="button"
                class="btn btn--ghost btn--sm"
                :disabled="isBusy(doc)"
                @click="handleReindex(doc)"
              >
                {{ doc.status === 'processing' ? '重建中…' : '重建索引' }}
              </button>
              <button
                type="button"
                class="btn btn--danger btn--sm"
                :disabled="isBusy(doc)"
                @click="deleting = doc"
              >
                删除
              </button>
            </div>
          </li>
        </ul>

        <div v-if="hasMore" class="docs__more">
          <button
            type="button"
            class="btn btn--ghost btn--sm"
            :disabled="loadingMore"
            @click="handleLoadMore"
          >
            {{ loadingMore ? '加载中…' : '加载更多文档' }}
          </button>
        </div>
      </template>
    </section>

    <!-- 文档详情 -->
    <AppModal
      v-if="detailId !== null"
      title="文档详情"
      :subtitle="detailDoc?.filename || `文档 #${detailId}`"
      wide
      @close="closeDetail"
    >
      <div v-if="detailLoading" class="docs__state">
        <span class="spinner"></span><span>正在加载文档详情…</span>
      </div>
      <div v-else-if="detailError" class="docs__state docs__state--error">
        <span>{{ detailError }}</span>
        <button type="button" class="btn btn--ghost btn--sm" @click="retryDetail">重试</button>
      </div>
      <template v-else-if="detailDoc">
        <dl class="doc-detail">
          <div class="doc-detail__item">
            <dt>文件名</dt>
            <dd>{{ detailDoc.filename }}</dd>
          </div>
          <div class="doc-detail__item">
            <dt>文件类型</dt>
            <dd>{{ detailDoc.file_type.toUpperCase() }}</dd>
          </div>
          <div class="doc-detail__item">
            <dt>文件大小</dt>
            <dd>{{ formatFileSize(detailDoc.file_size) }}</dd>
          </div>
          <div class="doc-detail__item">
            <dt>入库状态</dt>
            <dd>
              <span class="tag" :class="statusClass(detailDoc.status)">
                {{ statusLabel(detailDoc.status) }}
              </span>
            </dd>
          </div>
          <div class="doc-detail__item">
            <dt>切片数量</dt>
            <dd>{{ detailDoc.chunk_count }} 个</dd>
          </div>
          <div class="doc-detail__item">
            <dt>上传时间</dt>
            <dd>{{ formatDateTime(detailDoc.created_at) }}</dd>
          </div>
          <div class="doc-detail__item">
            <dt>文档 ID</dt>
            <dd>#{{ detailDoc.id }}</dd>
          </div>
          <div class="doc-detail__item">
            <dt>所属课程</dt>
            <dd>#{{ detailDoc.course_id }}</dd>
          </div>
        </dl>
        <p
          v-if="detailDoc.status === 'failed' && detailDoc.error_message"
          class="doc-detail__error"
        >
          {{ detailDoc.error_message }}
        </p>
        <div class="form-actions">
          <button
            type="button"
            class="btn btn--ghost"
            :disabled="fileBusyId === detailDoc.id"
            @click="handleOpenFile(detailDoc)"
          >
            {{ fileBusyId === detailDoc.id ? '获取中…' : fileActionLabel(detailDoc.file_type) }}
          </button>
          <button type="button" class="btn btn--primary" @click="closeDetail">关闭</button>
        </div>
      </template>
    </AppModal>

    <!-- 删除确认 -->
    <AppModal
      v-if="deleting"
      title="删除文档"
      :subtitle="`确定删除《${deleting.filename}》吗？`"
      @close="deleting = null"
    >
      <p class="confirm-text">
        删除后将同时移除该文档的<strong>原始文件与向量索引</strong>，其中的内容将不再被问答检索引用，且不可恢复。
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
.docs {
  margin-top: 18px;
  padding: 18px 20px 8px;
}

.docs--plain {
  margin-top: 16px;
  padding: 14px 0 0;
  border-top: 1px solid var(--line);
  background: transparent;
  border-radius: 0;
  box-shadow: none;
  backdrop-filter: none;
  -webkit-backdrop-filter: none;
}

.docs__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.docs__heading {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.docs__title {
  font-size: 16px;
  font-weight: 800;
  letter-spacing: -0.2px;
}

.docs--plain .docs__title {
  font-size: 14.5px;
}

.docs__state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 28px 12px;
  font-size: 13px;
  color: var(--ink-2);
}

.docs__state--error {
  flex-direction: column;
  gap: 8px;
  color: var(--danger);
  font-weight: 600;
  text-align: center;
}

.docs__empty {
  padding: 22px 12px 26px;
  text-align: center;
}

.docs__empty-title {
  font-size: 14px;
  font-weight: 800;
  color: var(--ink);
}

.docs__empty-desc {
  margin: 4px auto 0;
  max-width: 440px;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--ink-2);
}

.doc-rows {
  list-style: none;
}

.doc-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 0;
  border-top: 1px solid var(--line);
}

.doc-row__main {
  flex: 1;
  min-width: 0;
}

.doc-row__title {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 8px;
}

.doc-row__name {
  padding: 0;
  border: 0;
  background: transparent;
  font-family: inherit;
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink);
  text-align: left;
  word-break: break-all;
  cursor: pointer;
  transition: color 0.16s ease;
}

.doc-row__name:hover {
  color: var(--coral-deep);
  text-decoration: underline;
  text-underline-offset: 2px;
}

.doc-row__meta {
  margin-top: 3px;
  font-size: 12px;
  color: var(--ink-3);
}

.doc-row__error {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--danger);
}

.doc-row__actions {
  flex: none;
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 6px;
}

.docs__more {
  display: flex;
  justify-content: center;
  padding: 12px 0 14px;
  border-top: 1px solid var(--line);
}

.doc-detail {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.doc-detail__item {
  display: flex;
  gap: 10px;
  font-size: 13px;
  line-height: 1.6;
}

.doc-detail__item dt {
  flex: none;
  width: 76px;
  font-weight: 700;
  color: var(--ink-3);
}

.doc-detail__item dd {
  flex: 1;
  min-width: 0;
  color: var(--ink);
  word-break: break-word;
}

.doc-detail__error {
  margin-top: 12px;
  padding: 9px 12px;
  border-radius: var(--radius-sm);
  background: var(--danger-soft);
  font-size: 12.5px;
  line-height: 1.6;
  color: var(--danger);
  word-break: break-word;
}

.confirm-text {
  font-size: 13.5px;
  line-height: 1.75;
  color: var(--ink-2);
}

.confirm-text strong {
  color: var(--danger);
  font-weight: 800;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 16px;
}

@media (max-width: 640px) {
  .doc-row {
    flex-direction: column;
    align-items: stretch;
    gap: 8px;
  }
  .doc-row__actions {
    justify-content: flex-start;
  }
}
</style>
