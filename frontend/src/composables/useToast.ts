import { ref } from 'vue'

export type ToastType = 'success' | 'error' | 'info'

export interface ToastItem {
  id: number
  message: string
  type: ToastType
}

const toasts = ref<ToastItem[]>([])
let seed = 0

export function useToast() {
  function dismiss(id: number): void {
    toasts.value = toasts.value.filter((t) => t.id !== id)
  }

  function show(message: string, type: ToastType = 'info', duration = 2800): void {
    const id = ++seed
    toasts.value.push({ id, message, type })
    window.setTimeout(() => dismiss(id), duration)
  }

  return {
    toasts,
    show,
    dismiss,
    success: (m: string) => show(m, 'success'),
    error: (m: string) => show(m, 'error', 3600),
    info: (m: string) => show(m, 'info'),
  }
}
