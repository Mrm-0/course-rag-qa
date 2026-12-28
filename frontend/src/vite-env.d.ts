/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 接口基地址，默认 /api；开发环境由 Vite 代理到 http://localhost:8000 */
  readonly VITE_API_BASE_URL?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
