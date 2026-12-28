<script setup lang="ts">
import { ref } from 'vue'
import type { Source } from '@/types'

defineProps<{
  sources: Source[]
  active?: number | null
}>()

const expanded = ref<number[]>([])

function toggle(index: number): void {
  expanded.value = expanded.value.includes(index)
    ? expanded.value.filter((i) => i !== index)
    : [...expanded.value, index]
}
</script>

<template>
  <div class="sources">
    <div class="sources__head">
      <span class="sources__title">参考来源</span>
      <span class="sources__count">{{ sources.length }} 条</span>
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

.source__content.is-open {
  display: block;
  -webkit-line-clamp: unset;
}
</style>
