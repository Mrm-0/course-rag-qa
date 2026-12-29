<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getErrorMessage } from '@/api/http'
import { useToast } from '@/composables/useToast'
import { useCourseStore } from '@/stores/course'
import { formatDateTime } from '@/utils/format'
import type { Course } from '@/types'
import AppModal from '@/components/AppModal.vue'
import DocumentList from '@/components/DocumentList.vue'
import UploadPanel from '@/components/UploadPanel.vue'

const router = useRouter()
const courseStore = useCourseStore()
const toast = useToast()

const loading = computed(() => courseStore.loading)

onMounted(async () => {
  try {
    await courseStore.fetchCourses(true)
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
})

/* ---------- 新建 / 编辑 ---------- */
const formOpen = ref(false)
const editing = ref<Course | null>(null)
const form = reactive({ name: '', description: '' })
const formError = ref('')
const submitting = ref(false)

function openCreate(): void {
  editing.value = null
  form.name = ''
  form.description = ''
  formError.value = ''
  formOpen.value = true
}

function openEdit(course: Course): void {
  editing.value = course
  form.name = course.name
  form.description = course.description
  formError.value = ''
  formOpen.value = true
}

async function submitForm(): Promise<void> {
  const name = form.name.trim()
  if (!name) {
    formError.value = '请输入课程名称'
    return
  }
  if (name.length > 100) {
    formError.value = '课程名称不能超过 100 个字符'
    return
  }
  submitting.value = true
  formError.value = ''
  try {
    if (editing.value) {
      await courseStore.updateCourse(editing.value.id, {
        name,
        description: form.description.trim(),
      })
      toast.success('课程已更新')
    } else {
      const created = await courseStore.createCourse({
        name,
        description: form.description,
      })
      toast.success(`课程《${created.name}》已创建，可以上传资料了`)
    }
    formOpen.value = false
  } catch (err) {
    formError.value = getErrorMessage(err)
  } finally {
    submitting.value = false
  }
}

/* ---------- 删除 ---------- */
const deleting = ref<Course | null>(null)
const deleteBusy = ref(false)

async function confirmDelete(): Promise<void> {
  if (!deleting.value) return
  deleteBusy.value = true
  try {
    await courseStore.removeCourse(deleting.value.id)
    toast.success('课程已删除')
    deleting.value = null
  } catch (err) {
    toast.error(getErrorMessage(err))
  } finally {
    deleteBusy.value = false
  }
}

function selectCourse(id: number): void {
  courseStore.setCurrentCourse(id)
}

function goChat(id: number): void {
  courseStore.setCurrentCourse(id)
  void router.push('/chat')
}

async function loadMoreCourses(): Promise<void> {
  try {
    await courseStore.loadMoreCourses()
  } catch (err) {
    toast.error(getErrorMessage(err))
  }
}
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1 class="page-title">知识库管理</h1>
        <p class="page-sub">
          课程即知识库单元：在课程下上传资料，系统自动解析、切分并向量化入库
        </p>
      </div>
      <button type="button" class="btn btn--primary" @click="openCreate">＋ 新建课程</button>
    </div>

    <!-- 加载 / 空状态 -->
    <div v-if="loading && !courseStore.courses.length" class="kb-state glass">
      <span class="spinner"></span><span>正在加载课程…</span>
    </div>

    <div v-else-if="!courseStore.courses.length && !loading" class="kb-empty glass">
      <div class="empty">
        <span class="empty__mark"></span>
        <p class="empty__title">还没有课程</p>
        <p class="empty__desc">
          创建第一个课程，上传笔记、课件或教材后，就可以基于这些资料提问了。
        </p>
        <button type="button" class="btn btn--primary" @click="openCreate">创建课程</button>
      </div>
    </div>

    <template v-else>
      <div class="course-grid">
        <article
          v-for="c in courseStore.courses"
          :key="c.id"
          class="course-card glass"
          :class="{ 'is-current': c.id === courseStore.currentCourseId }"
          @click="selectCourse(c.id)"
        >
          <div class="course-card__top">
            <span class="course-card__mark" aria-hidden="true">{{ c.name.slice(0, 1) }}</span>
            <span v-if="c.id === courseStore.currentCourseId" class="tag tag--coral">
              当前课程
            </span>
          </div>
          <h2 class="course-card__name">{{ c.name }}</h2>
          <p class="course-card__desc" :class="{ 'is-empty': !c.description }">
            {{ c.description || '暂无描述' }}
          </p>
          <p class="course-card__meta">创建于 {{ formatDateTime(c.created_at) }}</p>
          <div class="course-card__actions" @click.stop>
            <button type="button" class="btn btn--primary btn--sm" @click="goChat(c.id)">
              去问答
            </button>
            <button type="button" class="btn btn--ghost btn--sm" @click="openEdit(c)">
              编辑
            </button>
            <button type="button" class="btn btn--danger btn--sm" @click="deleting = c">
              删除
            </button>
          </div>
        </article>
      </div>

      <div v-if="courseStore.hasMore" class="load-more">
        <button
          type="button"
          class="btn btn--ghost"
          :disabled="courseStore.loadingMore"
          @click="loadMoreCourses"
        >
          {{ courseStore.loadingMore ? '加载中…' : '加载更多课程' }}
        </button>
      </div>

      <UploadPanel
        v-if="courseStore.currentCourse"
        :key="courseStore.currentCourse.id"
        :course-id="courseStore.currentCourse.id"
        :course-name="courseStore.currentCourse.name"
      />

      <DocumentList
        v-if="courseStore.currentCourse"
        :key="`docs-${courseStore.currentCourse.id}`"
        :course-id="courseStore.currentCourse.id"
      />
    </template>

    <!-- 新建 / 编辑弹窗 -->
    <AppModal
      v-if="formOpen"
      :title="editing ? '编辑课程' : '新建课程'"
      :subtitle="editing ? '修改课程名称或描述' : '课程是知识库单元，创建后即可上传资料'"
      @close="formOpen = false"
    >
      <form class="course-form" @submit.prevent="submitForm">
        <label class="field">
          <span class="field__label">课程名称<em>*</em></span>
          <input
            v-model="form.name"
            class="input"
            type="text"
            maxlength="100"
            placeholder="例如：操作系统"
            autocomplete="off"
          />
          <span class="field__hint">{{ form.name.trim().length }} / 100</span>
        </label>

        <label class="field">
          <span class="field__label">课程描述</span>
          <textarea
            v-model="form.description"
            class="textarea"
            rows="3"
            placeholder="可选，简单描述课程内容或资料来源"
          ></textarea>
        </label>

        <p v-if="formError" class="form-error">{{ formError }}</p>

        <div class="form-actions">
          <button type="button" class="btn btn--ghost" @click="formOpen = false">取消</button>
          <button type="submit" class="btn btn--primary" :disabled="submitting">
            {{ submitting ? '保存中…' : editing ? '保存修改' : '创建课程' }}
          </button>
        </div>
      </form>
    </AppModal>

    <!-- 删除确认 -->
    <AppModal
      v-if="deleting"
      title="删除课程"
      :subtitle="`确定删除课程《${deleting.name}》吗？`"
      @close="deleting = null"
    >
      <p class="confirm-text">
        删除后将一并清空该课程下的<strong>全部文档、向量数据与历史会话</strong>，且不可恢复。
      </p>
      <div class="form-actions">
        <button type="button" class="btn btn--ghost" @click="deleting = null">取消</button>
        <button
          type="button"
          class="btn btn--danger"
          :disabled="deleteBusy"
          @click="confirmDelete"
        >
          {{ deleteBusy ? '删除中…' : '确认删除' }}
        </button>
      </div>
    </AppModal>
  </div>
</template>

<style scoped>
.kb-state {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 46px 20px;
  font-size: 13px;
  color: var(--ink-2);
}

.kb-empty {
  padding: 16px;
}

.course-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.load-more {
  display: flex;
  justify-content: center;
  margin: 16px 0 4px;
}

.course-card {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 18px 20px 16px;
  cursor: pointer;
  transition:
    border-color 0.16s ease,
    box-shadow 0.16s ease,
    transform 0.16s ease;
}

.course-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 14px 34px rgba(150, 110, 170, 0.18);
}

.course-card.is-current {
  border-color: rgba(255, 122, 92, 0.55);
  background: rgba(255, 255, 255, 0.72);
  box-shadow:
    0 10px 30px rgba(150, 110, 170, 0.14),
    0 0 0 4px rgba(255, 122, 92, 0.1);
}

.course-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.course-card__mark {
  width: 38px;
  height: 38px;
  border-radius: 14px;
  display: grid;
  place-items: center;
  background: var(--grad-warm);
  color: #fff;
  font-size: 16px;
  font-weight: 800;
  box-shadow: 0 6px 14px rgba(255, 107, 129, 0.3);
}

.course-card__name {
  font-size: 16.5px;
  font-weight: 800;
  letter-spacing: -0.2px;
  line-height: 1.35;
  word-break: break-word;
}

.course-card__desc {
  flex: 1;
  margin-top: 5px;
  font-size: 13px;
  line-height: 1.65;
  color: var(--ink-2);
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  overflow: hidden;
  word-break: break-word;
}

.course-card__desc.is-empty {
  color: var(--ink-4);
}

.course-card__meta {
  margin-top: 10px;
  font-size: 11.5px;
  color: var(--ink-3);
}

.course-card__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--line);
}

.course-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.form-error {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--danger);
  line-height: 1.6;
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 4px;
}

.confirm-text {
  font-size: 13.5px;
  line-height: 1.75;
  color: var(--ink-2);
}

.confirm-text strong {
  color: var(--danger);
  font-weight: 800;
}

@media (max-width: 760px) {
  .course-grid {
    grid-template-columns: 1fr;
  }
}
</style>
