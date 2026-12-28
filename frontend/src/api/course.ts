import { del, get, post, put } from './http'
import type { Course, CourseCreate, CourseUpdate } from '@/types'

export function listCourses(): Promise<Course[]> {
  return get<Course[]>('/courses')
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
