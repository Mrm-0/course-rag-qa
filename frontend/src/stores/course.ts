import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import * as courseApi from '@/api/course'
import { useDocumentStore } from './document'
import type { Course, CourseCreate, CourseUpdate } from '@/types'

const CURRENT_KEY = 'kb.currentCourseId'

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
  const loaded = ref(false)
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

  async function fetchCourses(force = false): Promise<Course[]> {
    if (loading.value) return courses.value
    if (loaded.value && !force) return courses.value
    loading.value = true
    try {
      const list = await courseApi.listCourses()
      courses.value = list
      loaded.value = true
      if (currentCourseId.value == null || !list.some((c) => c.id === currentCourseId.value)) {
        setCurrentCourse(list[0]?.id ?? null)
      }
      return list
    } finally {
      loading.value = false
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

  return {
    courses,
    loading,
    loaded,
    currentCourseId,
    currentCourse,
    setCurrentCourse,
    courseName,
    fetchCourses,
    createCourse,
    updateCourse,
    removeCourse,
  }
})
