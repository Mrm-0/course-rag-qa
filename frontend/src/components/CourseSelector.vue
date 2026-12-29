<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import type { Course } from '@/types'

const props = defineProps<{
  modelValue: number | null
  courses: Course[]
  disabled?: boolean
}>()

const emit = defineEmits<{ 'update:modelValue': [value: number | null] }>()

const open = ref(false)
const activeIndex = ref(0)
const rootRef = ref<HTMLElement | null>(null)
const listRef = ref<HTMLElement | null>(null)

const isDisabled = computed(() => props.disabled || !props.courses.length)
const selected = computed(() => props.courses.find((c) => c.id === props.modelValue) ?? null)
const selectedIndex = computed(() => props.courses.findIndex((c) => c.id === props.modelValue))

function scrollActiveIntoView(): void {
  void nextTick(() => {
    const el = listRef.value?.children[activeIndex.value] as HTMLElement | undefined
    el?.scrollIntoView({ block: 'nearest' })
  })
}

function openMenu(): void {
  if (isDisabled.value) return
  open.value = true
  activeIndex.value = selectedIndex.value >= 0 ? selectedIndex.value : 0
  scrollActiveIntoView()
}

function closeMenu(): void {
  open.value = false
}

function toggle(): void {
  if (open.value) closeMenu()
  else openMenu()
}

function selectCourse(course: Course): void {
  emit('update:modelValue', course.id)
  closeMenu()
}

function onKeydown(e: KeyboardEvent): void {
  if (isDisabled.value) return
  const len = props.courses.length
  if (!open.value) {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      openMenu()
    }
    return
  }
  switch (e.key) {
    case 'ArrowDown':
      e.preventDefault()
      activeIndex.value = (activeIndex.value + 1) % len
      scrollActiveIntoView()
      break
    case 'ArrowUp':
      e.preventDefault()
      activeIndex.value = (activeIndex.value - 1 + len) % len
      scrollActiveIntoView()
      break
    case 'Home':
      e.preventDefault()
      activeIndex.value = 0
      scrollActiveIntoView()
      break
    case 'End':
      e.preventDefault()
      activeIndex.value = len - 1
      scrollActiveIntoView()
      break
    case 'Enter':
    case ' ':
      e.preventDefault()
      selectCourse(props.courses[activeIndex.value]!)
      break
    case 'Escape':
      e.preventDefault()
      closeMenu()
      break
    case 'Tab':
      closeMenu()
      break
  }
}

function onDocPointerDown(e: PointerEvent): void {
  if (!open.value) return
  if (rootRef.value && !rootRef.value.contains(e.target as Node)) closeMenu()
}

watch(isDisabled, (v) => {
  if (v) closeMenu()
})

onMounted(() => {
  document.addEventListener('pointerdown', onDocPointerDown)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocPointerDown)
})
</script>

<template>
  <div ref="rootRef" class="course-select">
    <span id="course-select-label" class="course-select__label">当前课程</span>
    <div class="course-select__control">
      <button
        type="button"
        class="course-select__select"
        :class="{ 'is-open': open }"
        :disabled="isDisabled"
        aria-haspopup="listbox"
        :aria-expanded="open"
        aria-labelledby="course-select-label"
        @click="toggle"
        @keydown="onKeydown"
      >
        <svg class="course-select__icon" width="15" height="15" viewBox="0 0 24 24" aria-hidden="true">
          <path
            d="M12 7.5C10.3 6.2 8.2 5.6 5.5 6v12c2.7-.4 4.8.2 6.5 1.5 1.7-1.3 3.8-1.9 6.5-1.5V6c-2.7-.4-4.8.2-6.5 1.5Z"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
          <path
            d="M12 7.5v12"
            fill="none"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
          />
        </svg>
        <span class="course-select__value">{{ selected ? selected.name : '暂无课程' }}</span>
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
      </button>

      <Transition name="drop">
        <ul
          v-if="open"
          ref="listRef"
          class="course-select__menu"
          role="listbox"
          aria-labelledby="course-select-label"
        >
          <li
            v-for="(c, i) in courses"
            :key="c.id"
            role="option"
            :aria-selected="c.id === modelValue"
            class="course-select__option"
            :class="{ 'is-active': i === activeIndex, 'is-selected': c.id === modelValue }"
            @mouseenter="activeIndex = i"
            @mousedown.prevent
            @click="selectCourse(c)"
          >
            <span class="course-select__option-name">{{ c.name }}</span>
            <svg
              v-if="c.id === modelValue"
              class="course-select__check"
              width="14"
              height="14"
              viewBox="0 0 20 20"
              aria-hidden="true"
            >
              <path
                d="M4.5 10.5 8.5 14.5 15.5 6"
                fill="none"
                stroke="currentColor"
                stroke-width="2"
                stroke-linecap="round"
                stroke-linejoin="round"
              />
            </svg>
          </li>
        </ul>
      </Transition>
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
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 10px 38px 10px 34px;
  border-radius: var(--radius-md);
  border: 1px solid rgba(255, 255, 255, 0.9);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.86) 0%, rgba(255, 255, 255, 0.58) 100%);
  box-shadow:
    0 2px 10px rgba(150, 110, 170, 0.1),
    inset 0 1px 0 rgba(255, 255, 255, 0.9),
    0 0 0 1px rgba(90, 60, 110, 0.06);
  font-size: 14px;
  font-weight: 700;
  color: var(--ink);
  text-align: left;
  cursor: pointer;
  outline: none;
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease,
    background 0.16s ease;
}

.course-select__select:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.94);
  border-color: rgba(255, 122, 92, 0.3);
  box-shadow:
    0 6px 16px rgba(150, 110, 170, 0.16),
    0 0 0 1px rgba(90, 60, 110, 0.05);
}

.course-select__select:focus-visible,
.course-select__select.is-open {
  background: #fff;
  border-color: rgba(255, 122, 92, 0.55);
  box-shadow:
    0 0 0 3px rgba(255, 122, 92, 0.14),
    0 6px 16px rgba(150, 110, 170, 0.12);
}

.course-select__select:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.course-select__icon {
  position: absolute;
  left: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: var(--coral);
  opacity: 0.85;
  pointer-events: none;
  transition: color 0.16s ease;
}

.course-select__value {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.course-select__arrow {
  position: absolute;
  right: 8px;
  top: 50%;
  width: 22px;
  height: 22px;
  padding: 4px;
  border-radius: 50%;
  background: rgba(255, 122, 92, 0.12);
  color: #d9562f;
  pointer-events: none;
  transform: translateY(-50%);
  transition:
    background 0.16s ease,
    color 0.16s ease,
    transform 0.2s ease;
}

.course-select__select:hover:not(:disabled) .course-select__icon,
.course-select__select:focus-visible .course-select__icon,
.course-select__select.is-open .course-select__icon {
  color: var(--coral-deep);
}

.course-select__select:hover:not(:disabled) .course-select__arrow {
  background: rgba(255, 122, 92, 0.2);
  color: var(--coral-deep);
}

.course-select__select:focus-visible .course-select__arrow,
.course-select__select.is-open .course-select__arrow {
  background: var(--coral-soft);
  color: var(--coral-deep);
  transform: translateY(-50%) rotate(180deg);
}

/* ---------- 下拉菜单 ---------- */
.course-select__menu {
  position: absolute;
  top: calc(100% + 6px);
  left: 0;
  right: 0;
  z-index: 20;
  max-height: 240px;
  overflow-y: auto;
  overscroll-behavior: contain;
  list-style: none;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 6px;
  border-radius: var(--radius-md);
  border: 1px solid var(--glass-border);
  background: rgba(255, 255, 255, 0.94);
  backdrop-filter: blur(16px);
  -webkit-backdrop-filter: blur(16px);
  box-shadow:
    0 16px 36px -8px rgba(130, 90, 150, 0.28),
    0 2px 8px rgba(150, 110, 170, 0.12),
    inset 0 1px 0 #fff;
}

.course-select__option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 10px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
  cursor: pointer;
  transition:
    background 0.14s ease,
    color 0.14s ease;
}

.course-select__option.is-active {
  background: var(--coral-soft);
  color: #d9562f;
}

.course-select__option.is-selected {
  font-weight: 800;
}

.course-select__option.is-selected.is-active {
  background: rgba(255, 122, 92, 0.22);
}

.course-select__option-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.course-select__check {
  flex: none;
  color: var(--coral);
}

.course-select__menu::-webkit-scrollbar {
  width: 6px;
}

.course-select__menu::-webkit-scrollbar-thumb {
  border-radius: 99px;
  background: rgba(150, 110, 170, 0.22);
}

.drop-enter-active,
.drop-leave-active {
  transition:
    opacity 0.16s ease,
    transform 0.16s ease;
}

.drop-enter-from,
.drop-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.98);
}

@media (prefers-reduced-motion: reduce) {
  .drop-enter-active,
  .drop-leave-active {
    transition: none;
  }
}
</style>
