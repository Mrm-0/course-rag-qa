<script setup lang="ts">
import { ref, watch } from 'vue'
import { getErrorMessage } from '@/api/http'
import { useToast } from '@/composables/useToast'
import {
  fileTypeFromName,
  isPreviewableType,
  openDocumentFile,
} from '@/utils/documentFile'
import type { Source } from '@/types'

const props = defineProps<{
  sources: Source[]
  active?: number | null
}>()

const toast = useToast()
const expanded = ref<number[]>([])
const fileBusyId = ref<number | null>(null)

/** 正文 [n] 被点击时自动展开对应来源片段，便于直接查看命中内容 */
watch(
  () => props.active,
  (idx) => {
    if (idx != null && !expanded.value.includes(idx)) {
      expanded.value = [...expanded.value, idx]
    }
  },
)

function toggle(index: number): void {
  expanded.value = expanded.value.includes(index)
    ? expanded.value.filter((i) => i !== index)
    : [...expanded.value, index]
}

function sourceActionLabel(s: Source): string {
  return isPreviewableType(fileTypeFromName(s.filename)) ? '查看原文' : '下载原文'
}

async function openSource(s: Source): Promise<void> {
  if (s.document_id == null || fileBusyId.value != null) return
  fileBusyId.value = s.document_id
  try {
    await openDocumentFile(
      s.document_id,
      fileTypeFromName(s.filename),
      s.filename || 'document',
    )
  } catch (err) {
    toast.error(getErrorMessage(err))
  } finally {
    fileBusyId.value = null
  }
}
</script>

<template>
  <div class="sources">
    <div class="sources__head">
      <span class="sources__title">参考来源</span>
      <span class="sources__count">{{ sources.length }} 条</span>
      <span class="sources__tip">点击正文 [n] 定位来源</span>
    </div>
    <ul class="sources__list">
      <li
        v-for="s in sources"
        :key="s.index"
        class="source"
        :class="{ 'is-active': active === s.index }"
        :data-source-index="s.index"
      >
        <div class="source__top">
          <span class="source__index">[{{ s.index }}]</span>
          <span class="source__name">{{ s.filename || '未知来源' }}</span>
          <span v-if="s.page != null" class="source__meta">第 {{ s.page }} 页</span>
          <span v-if="s.score != null" class="source__meta">相似度 {{ s.score.toFixed(2) }}</span>
          <button
            v-if="s.document_id != null"
            type="button"
            class="source__open"
            :disabled="fileBusyId === s.document_id"
            :title="
              isPreviewableType(fileTypeFromName(s.filename))
                ? '在新标签页预览原文'
                : '下载原始文件'
            "
            @click.stop="openSource(s)"
          >
            {{ fileBusyId === s.document_id ? '获取中…' : sourceActionLabel(s) }}
          </button>
        </div>
        <p
          class="source__content"
          :class="{ 'is-open': expanded.includes(s.index) }"
          :title="expanded.includes(s.index) ? '点击收起' : '点击展开'"
          @click="toggle(s.index)"
        >
          {{ s.content }}
        </p>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.sources {
  margin-top: 8px;
  padding: 10px 12px;
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.42);
  border: 1px solid rgba(255, 255, 255, 0.7);
}

.sources__head {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
}

.sources__title {
  font-size: 11.5px;
  font-weight: 800;
  color: var(--ink-2);
  letter-spacing: 0.02em;
}

.sources__count {
  font-size: 10.5px;
  font-weight: 700;
  color: var(--ink-3);
  background: rgba(160, 130, 190, 0.14);
  padding: 1px 7px;
  border-radius: 99px;
}

.sources__tip {
  margin-left: auto;
  font-size: 10.5px;
  color: var(--ink-3);
  white-space: nowrap;
}

.sources__list {
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.source {
  padding: 7px 9px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.55);
  border: 1px solid transparent;
  transition:
    border-color 0.16s ease,
    background 0.16s ease;
}

.source.is-active {
  background: #fff;
  border-color: rgba(255, 122, 92, 0.5);
  box-shadow: 0 4px 12px rgba(255, 122, 92, 0.14);
}

.source__top {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px 8px;
}

.source__index {
  font-size: 11px;
  font-weight: 800;
  color: #c94a2c;
  background: var(--coral-soft);
  padding: 0 6px;
  border-radius: 6px;
  line-height: 1.6;
  flex: none;
}

.source__name {
  font-size: 12px;
  font-weight: 700;
  color: var(--ink);
  word-break: break-all;
}

.source__meta {
  font-size: 10.5px;
  color: var(--ink-3);
  white-space: nowrap;
}

.source__content {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--ink-2);
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  overflow: hidden;
  cursor: pointer;
}

.source__open {
  margin-left: auto;
  padding: 1px 8px;
  border-radius: 99px;
  border: 1px solid var(--glass-border);
  background: rgba(255, 255, 255, 0.72);
  font-size: 10.5px;
  font-weight: 700;
  color: var(--ink-2);
  white-space: nowrap;
  cursor: pointer;
  transition:
    background 0.16s ease,
    color 0.16s ease,
    border-color 0.16s ease;
}

.source__open:hover:not(:disabled) {
  background: #fff;
  color: var(--coral-deep);
  border-color: rgba(255, 122, 92, 0.4);
}

.source__open:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.source__content.is-open {
  display: block;
  -webkit-line-clamp: unset;
}
</style>
