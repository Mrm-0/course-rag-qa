<script setup lang="ts">
import { ref } from 'vue'
import { ALLOWED_EXTENSIONS, MAX_FILE_SIZE, getFileExtension } from '@/api/document'
import { getErrorMessage } from '@/api/http'
import { useDocumentStore } from '@/stores/document'
import { useToast } from '@/composables/useToast'

const props = defineProps<{
  courseId: number
  courseName: string
  /** 嵌入弹窗等场景时去掉外层玻璃卡片样式与内部标题 */
  plain?: boolean
}>()

const docStore = useDocumentStore()
const toast = useToast()

const ACCEPT = ALLOWED_EXTENSIONS.map((ext) => `.${ext}`).join(',')

const fileInputRef = ref<HTMLInputElement | null>(null)
const uploading = ref(false)
const progress = ref(0)
const dragOver = ref(false)
const errorMsg = ref('')

function validate(file: File): string {
  const ext = getFileExtension(file.name)
  if (!file.name || !(ALLOWED_EXTENSIONS as readonly string[]).includes(ext)) {
    return '仅支持 .pdf / .docx / .pptx / .md / .markdown / .txt 格式的文件'
  }
  if (file.size === 0) return '文件内容为空'
  if (file.size > MAX_FILE_SIZE) return '文件大小超过 50MB 限制'
  return ''
}

function pickFile(): void {
  if (uploading.value) return
  fileInputRef.value?.click()
}

function onInputChange(e: Event): void {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (file) void handleFile(file)
}

function onDrop(e: DragEvent): void {
  dragOver.value = false
  if (uploading.value) return
  const file = e.dataTransfer?.files?.[0]
  if (file) void handleFile(file)
}

async function handleFile(file: File): Promise<void> {
  errorMsg.value = ''
  const invalid = validate(file)
  if (invalid) {
    errorMsg.value = invalid
    toast.error(invalid)
    return
  }

  uploading.value = true
  progress.value = 0
  try {
    const doc = await docStore.upload(props.courseId, file, (p) => {
      progress.value = p
    })
    const finalDoc =
      doc.status === 'processing' || doc.status === 'pending'
        ? await docStore.waitForProcessing(props.courseId, doc.id)
        : doc
    if (finalDoc.status === 'ready') {
      toast.success(`《${finalDoc.filename}》已入库，共 ${finalDoc.chunk_count} 个切片`)
    } else if (finalDoc.status === 'failed') {
      const msg = finalDoc.error_message || '文档入库失败'
      errorMsg.value = msg
      toast.error(msg)
    } else {
      toast.info(`《${finalDoc.filename}》仍在后台处理中，稍后可在文档列表查看`)
    }
  } catch (err) {
    const msg = getErrorMessage(err)
    errorMsg.value = msg
    toast.error(msg)
  } finally {
    uploading.value = false
  }
}
</script>

<template>
  <section
    class="upload"
    :class="plain ? 'upload--plain' : 'glass'"
    :aria-label="`上传资料到 ${courseName}`"
  >
    <header v-if="!plain" class="upload__head">
      <div class="upload__heading">
        <span class="upload__badge" aria-hidden="true">↑</span>
        <div>
          <h2 class="upload__title">上传课程资料</h2>
          <p class="upload__sub">
            资料将归属到 <strong>《{{ courseName }}》</strong>，上传后自动解析、切分并向量化入库
          </p>
        </div>
      </div>
    </header>

    <input
      ref="fileInputRef"
      class="upload__input"
      type="file"
      :accept="ACCEPT"
      tabindex="-1"
      aria-hidden="true"
      @change="onInputChange"
    />

    <div
      class="upload__zone"
      :class="{ 'is-drag': dragOver, 'is-busy': uploading }"
      role="button"
      tabindex="0"
      :aria-disabled="uploading"
      @click="pickFile"
      @keydown.enter.prevent="pickFile"
      @keydown.space.prevent="pickFile"
      @dragover.prevent="dragOver = true"
      @dragleave.prevent="dragOver = false"
      @drop.prevent="onDrop"
    >
      <template v-if="uploading">
        <span class="spinner"></span>
        <p class="upload__zone-title">正在上传…</p>
        <div class="upload__bar"><i :style="{ width: `${progress}%` }"></i></div>
        <p class="upload__zone-desc">
          {{
            progress < 100
              ? `上传中 ${progress}%`
              : '文件已上传，正在后台解析与向量化，普通文档约需数秒'
          }}
        </p>
      </template>
      <template v-else>
        <span class="upload__icon" aria-hidden="true">＋</span>
        <p class="upload__zone-title">点击选择文件，或拖拽文件到此处</p>
        <p class="upload__zone-desc">支持 .pdf / .docx / .pptx / .md / .markdown / .txt，单文件不超过 50MB</p>
      </template>
    </div>

    <p v-if="errorMsg && !uploading" class="upload__error">{{ errorMsg }}</p>
  </section>
</template>

<style scoped>
.upload {
  margin-top: 18px;
  padding: 18px 20px 20px;
}

.upload--plain {
  margin-top: 0;
  padding: 0;
  background: transparent;
  border: 0;
  border-radius: 0;
  box-shadow: none;
  backdrop-filter: none;
  -webkit-backdrop-filter: none;
}

.upload__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}

.upload__heading {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.upload__badge {
  flex: none;
  width: 38px;
  height: 38px;
  border-radius: 14px;
  display: grid;
  place-items: center;
  background: var(--grad-warm);
  color: #fff;
  font-size: 18px;
  font-weight: 800;
  box-shadow: 0 6px 14px rgba(255, 107, 129, 0.3);
}

.upload__title {
  font-size: 16px;
  font-weight: 800;
  letter-spacing: -0.2px;
}

.upload__sub {
  margin-top: 2px;
  font-size: 12.5px;
  color: var(--ink-2);
}

.upload__sub strong {
  color: var(--ink);
}

.upload__input {
  display: none;
}

.upload__zone {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 150px;
  padding: 22px 18px;
  border-radius: var(--radius-lg);
  border: 1.5px dashed rgba(255, 122, 92, 0.45);
  background: rgba(255, 255, 255, 0.45);
  text-align: center;
  cursor: pointer;
  outline: none;
  transition:
    background 0.16s ease,
    border-color 0.16s ease,
    transform 0.16s ease;
}

.upload__zone:hover,
.upload__zone:focus-visible,
.upload__zone.is-drag {
  background: rgba(255, 255, 255, 0.78);
  border-color: var(--coral);
}

.upload__zone.is-drag {
  transform: scale(1.01);
}

.upload__zone.is-busy {
  cursor: progress;
  border-style: solid;
  border-color: rgba(255, 122, 92, 0.4);
  background: rgba(255, 255, 255, 0.72);
}

.upload__icon {
  width: 42px;
  height: 42px;
  border-radius: 50%;
  display: grid;
  place-items: center;
  background: rgba(255, 122, 92, 0.16);
  color: var(--coral-deep);
  font-size: 22px;
  font-weight: 800;
  line-height: 1;
}

.upload__zone-title {
  font-size: 14.5px;
  font-weight: 800;
  color: var(--ink);
}

.upload__zone-desc {
  font-size: 12.5px;
  color: var(--ink-2);
}

.upload__bar {
  width: min(320px, 82%);
  height: 8px;
  margin-top: 4px;
  border-radius: 99px;
  background: rgba(255, 122, 92, 0.16);
  overflow: hidden;
}

.upload__bar i {
  display: block;
  height: 100%;
  border-radius: 99px;
  background: var(--grad-warm);
  transition: width 0.2s ease;
}

.upload__error {
  margin-top: 10px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--danger);
}
</style>
