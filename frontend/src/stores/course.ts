import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import * as courseApi from '@/api/course'
import { useDocumentStore } from './document'
import type { Course, CourseCreate, CourseUpdate } from '@/types'

const CURRENT_KEY = 'kb.currentCourseId'
const PAGE_SIZE = 50

function readStoredId(): number | null {
  try {
    const raw = sessionStorage.getItem(CURRENT_KEY)
    const n = raw ? Number(raw) : NaN
    return Number.isInteger(n) && n > 0 ? n : null
  } catch {
    return null
  }
}

export const useCourseStore = defineStore('course', () => {
  const courses = ref<Course[]>([])
  const loading = ref(false)
  const loadingMore = ref(false)
  const loaded = ref(false)
  const hasMore = ref(false)
  const currentCourseId = ref<number | null>(readStoredId())

  const currentCourse = computed(
    () => courses.value.find((c) => c.id === currentCourseId.value) ?? null,
  )

  function setCurrentCourse(id: number | null): void {
    currentCourseId.value = id
    try {
      if (id == null) sessionStorage.removeItem(CURRENT_KEY)
      else sessionStorage.setItem(CURRENT_KEY, String(id))
    } catch {
      /* 隐私模式下忽略存储失败 */
    }
  }

  function courseName(id: number): string {
    return courses.value.find((c) => c.id === id)?.name ?? `课程 #${id}`
  }

  let fetchSeq = 0

  async function fetchCourses(force = false): Promise<Course[]> {
    if (loading.value) return courses.value
    if (loaded.value && !force) return courses.value
    const seq = ++fetchSeq
    loading.value = true
    loadingMore.value = false
    try {
      const list = await courseApi.listCourses({ limit: PAGE_SIZE, offset: 0 })
      if (seq !== fetchSeq) return courses.value
      courses.value = list
      hasMore.value = list.length === PAGE_SIZE
      loaded.value = true
      if (currentCourseId.value == null || !list.some((c) => c.id === currentCourseId.value)) {
        setCurrentCourse(list[0]?.id ?? null)
      }
      return list
    } finally {
      if (seq === fetchSeq) loading.value = false
    }
  }

  /** 加载更多课程（按 id 倒序追加并去重） */
  async function loadMoreCourses(): Promise<Course[]> {
    if (loading.value || loadingMore.value || !hasMore.value) return courses.value
    const seq = fetchSeq
    loadingMore.value = true
    try {
      const list = await courseApi.listCourses({
        limit: PAGE_SIZE,
        offset: courses.value.length,
      })
      if (seq !== fetchSeq) return courses.value
      const existing = new Set(courses.value.map((c) => c.id))
      courses.value = [...courses.value, ...list.filter((c) => !existing.has(c.id))]
      hasMore.value = list.length === PAGE_SIZE
      return list
    } finally {
      if (seq === fetchSeq) loadingMore.value = false
    }
  }

  async function createCourse(payload: CourseCreate): Promise<Course> {
    const created = await courseApi.createCourse({
      name: payload.name.trim(),
      description: payload.description?.trim() ?? '',
    })
    courses.value.unshift(created)
    setCurrentCourse(created.id)
    return created
  }

  async function updateCourse(id: number, payload: CourseUpdate): Promise<Course> {
    const updated = await courseApi.updateCourse(id, payload)
    const idx = courses.value.findIndex((c) => c.id === id)
    if (idx >= 0) courses.value[idx] = updated
    return updated
  }

  async function removeCourse(id: number): Promise<void> {
    await courseApi.deleteCourse(id)
    courses.value = courses.value.filter((c) => c.id !== id)
    useDocumentStore().clearCourse(id)
    if (currentCourseId.value === id) {
      setCurrentCourse(courses.value[0]?.id ?? null)
    }
  }

  /** 退出登录 / 切换账号时清空课程缓存，避免残留上一用户数据 */
  function reset(): void {
    fetchSeq++
    courses.value = []
    loading.value = false
    loadingMore.value = false
    loaded.value = false
    hasMore.value = false
    setCurrentCourse(null)
  }

  return {
    courses,
    loading,
    loadingMore,
    loaded,
    hasMore,
    currentCourseId,
    currentCourse,
    setCurrentCourse,
    courseName,
    fetchCourses,
    loadMoreCourses,
    createCourse,
    updateCourse,
    removeCourse,
    reset,
  }
})
