<script setup lang="ts">
import type { Course } from '@/types'

defineProps<{
  modelValue: number | null
  courses: Course[]
  disabled?: boolean
}>()

const emit = defineEmits<{ 'update:modelValue': [value: number | null] }>()

function onChange(e: Event): void {
  const value = Number((e.target as HTMLSelectElement).value)
  emit('update:modelValue', Number.isInteger(value) && value > 0 ? value : null)
}
</script>

<template>
  <div class="course-select">
    <span class="course-select__label">当前课程</span>
    <div class="course-select__control">
      <select
        class="course-select__select"
        :value="modelValue ?? ''"
        :disabled="disabled || !courses.length"
        aria-label="选择当前课程"
        @change="onChange"
      >
        <option v-if="!courses.length" value="" disabled>暂无课程</option>
        <option v-for="c in courses" :key="c.id" :value="c.id">{{ c.name }}</option>
      </select>
      <svg class="course-select__arrow" width="14" height="14" viewBox="0 0 20 20" aria-hidden="true">
        <path
          d="M5 7.5 10 12.5 15 7.5"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
        />
      </svg>
    </div>
  </div>
</template>

<style scoped>
.course-select {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.course-select__label {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--ink-2);
}

.course-select__control {
  position: relative;
}

.course-select__select {
  appearance: none;
  -webkit-appearance: none;
  width: 100%;
  padding: 9px 34px 9px 14px;
  border-radius: var(--radius-md);
  border: 1px solid var(--glass-border);
  background: rgba(255, 255, 255, 0.72);
  font-size: 14px;
  font-weight: 700;
  color: var(--ink);
  cursor: pointer;
  outline: none;
  text-overflow: ellipsis;
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease;
}

.course-select__select:focus-visible {
  border-color: rgba(255, 122, 92, 0.55);
  box-shadow: 0 0 0 3px rgba(255, 122, 92, 0.14);
}

.course-select__select:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.course-select__arrow {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--ink-3);
  pointer-events: none;
}
</style>
