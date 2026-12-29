import { del, get, post, put } from './http'
import type { Course, CourseCreate, CourseUpdate, PaginationParams } from '@/types'

/** 课程列表（按 id 倒序；支持 limit / offset 分页，默认 50 条） */
export function listCourses(params: PaginationParams = {}): Promise<Course[]> {
  return get<Course[]>('/courses', { params })
}

export function getCourse(id: number): Promise<Course> {
  return get<Course>(`/courses/${id}`)
}

export function createCourse(payload: CourseCreate): Promise<Course> {
  return post<Course>('/courses', payload)
}

export function updateCourse(id: number, payload: CourseUpdate): Promise<Course> {
  return put<Course>(`/courses/${id}`, payload)
}

export function deleteCourse(id: number): Promise<void> {
  return del(`/courses/${id}`)
}
