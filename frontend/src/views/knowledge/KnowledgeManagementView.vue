<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { FileText, Trash2, Upload, Loader, AlertCircle, CheckCircle, XCircle, Library } from 'lucide-vue-next'
import SkeletonLoader from '@/components/shared/SkeletonLoader.vue'
import EmptyState from '@/components/shared/EmptyState.vue'
import { useAuthStore } from '@/stores/auth'
import * as knowledgeApi from '@/api/knowledge'
import { ApiError } from '@/api/client'
import { useToastStore } from '@/stores/toast'
import type { KnowledgeDocumentSummary, KnowledgeBaseResponse } from '@/types/api'

const authStore = useAuthStore()
const toastStore = useToastStore()

const PAGE_SIZE = 20

const documents = ref<KnowledgeDocumentSummary[]>([])
const total = ref(0)
const offset = ref(0)
const loadStatus = ref<'idle' | 'loading' | 'error'>('idle')
const loadError = ref('')
const uploadStatus = ref<'idle' | 'uploading' | 'success' | 'error'>('idle')
const uploadError = ref('')
const pendingFile = ref<File | null>(null)
const deletingUuid = ref<string | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)
const isDragging = ref(false)

// Knowledge base selector
const knowledgeBases = ref<KnowledgeBaseResponse[]>([])
const selectedKbUuid = ref<string | null>(null)

const isAdmin = computed(() => authStore.user?.role === 'admin')
const hasMore = computed(() => offset.value + PAGE_SIZE < total.value)
const isEmpty = computed(() => loadStatus.value !== 'loading' && documents.value.length === 0)

const allowedExtensions = ['.txt', '.md', '.pdf']

function statusIcon(status: string) {
  switch (status) {
    case 'ready': return CheckCircle
    case 'failed': return XCircle
    default: return Loader
  }
}

function statusLabel(status: string): string {
  const labels: Record<string, string> = {
    uploaded: '已上传',
    parsing: '解析中',
    parsed: '已解析',
    embedding: '嵌入中',
    ready: '就绪',
    failed: '失败',
    deleted: '已删除',
  }
  return labels[status] ?? status
}

function statusClass(status: string): string {
  if (status === 'ready') return 'status-ready'
  if (status === 'failed') return 'status-failed'
  return 'status-pending'
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

async function loadDocuments(): Promise<void> {
  loadStatus.value = 'loading'
  loadError.value = ''
  try {
    const data = await knowledgeApi.listDocuments(offset.value, PAGE_SIZE)
    documents.value = data.documents
    total.value = data.total
    loadStatus.value = 'idle'
  } catch (err) {
    loadStatus.value = 'error'
    loadError.value = err instanceof ApiError ? err.message : '加载文档列表失败。'
    toastStore.error(loadError.value)
  }
}

async function goToPage(newOffset: number): Promise<void> {
  offset.value = newOffset
  await loadDocuments()
}

function handleFileSelect(event: Event): void {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (file) {
    pickFile(file)
  }
}

function pickFile(file: File): void {
  const ext = '.' + file.name.split('.').pop()?.toLowerCase()
  if (!allowedExtensions.includes(ext)) {
    uploadStatus.value = 'error'
    uploadError.value = '仅支持 .txt、.md、.pdf 格式文件。'
    pendingFile.value = null
    return
  }
  pendingFile.value = file
  uploadStatus.value = 'idle'
  uploadError.value = ''
}

async function doUpload(): Promise<void> {
  if (!pendingFile.value) return
  uploadStatus.value = 'uploading'
  uploadError.value = ''
  try {
    await knowledgeApi.uploadDocument(pendingFile.value, selectedKbUuid.value)
    uploadStatus.value = 'success'
    pendingFile.value = null
    toastStore.success('上传成功，文档正在处理中。')
    if (fileInput.value) {
      fileInput.value.value = ''
    }
    await Promise.all([loadDocuments(), loadKnowledgeBases()])
  } catch (err) {
    uploadStatus.value = 'error'
    const detailMsg = (err as any)?.details?.document?.error_message
    uploadError.value = detailMsg || (err instanceof ApiError ? err.message : '上传失败，请重试。')
    toastStore.error(uploadError.value)
  }
}

async function doDelete(uuid: string): Promise<void> {
  if (!confirm('确认删除该文档？此操作不可逆。')) return
  deletingUuid.value = uuid
  try {
    await knowledgeApi.deleteDocument(uuid)
    toastStore.success('文档已删除')
    await Promise.all([loadDocuments(), loadKnowledgeBases()])
  } catch {
    // 静默处理，列表会反映当前状态
  } finally {
    deletingUuid.value = null
  }
}

function onDragOver(e: DragEvent): void {
  e.preventDefault()
  isDragging.value = true
}

async function loadKnowledgeBases(): Promise<void> {
  try {
    // First, repair any historical drift in document counts
    await knowledgeApi.repairKnowledgeBaseCounts()
  } catch {
    // Best-effort, fall through to normal listing
  }
  try {
    const data = await knowledgeApi.listKnowledgeBases(0, 50)
    knowledgeBases.value = data.knowledge_bases
    if (!selectedKbUuid.value && data.knowledge_bases.length > 0) {
      const defaultKb = data.knowledge_bases.find(kb => kb.collection_name === 'default')
      selectedKbUuid.value = (defaultKb ?? data.knowledge_bases[0]).uuid
    }
  } catch {
    // Non-critical
  }
}

function onDragLeave(): void {
  isDragging.value = false
}

function onDrop(e: DragEvent): void {
  e.preventDefault()
  isDragging.value = false
  const file = e.dataTransfer?.files?.[0]
  if (file) {
    pickFile(file)
  }
}

onMounted(() => {
  void loadDocuments()
  void loadKnowledgeBases()
})
</script>

<template>
  <main class="knowledge-page">
    <header class="page-header">
      <h1>知识库管理</h1>
      <p>上传可检索文档，控制 AI 客服回答时可引用的知识范围。</p>
    </header>

    <!-- Upload Section -->
    <section class="upload-section" aria-label="上传文档">
      <!-- KB selector -->
      <div v-if="knowledgeBases.length > 0" class="kb-selector">
        <Library :size="16" aria-hidden="true" />
        <label>
          目标知识库：
          <select v-model="selectedKbUuid" class="kb-select">
            <option
              v-for="kb in knowledgeBases"
              :key="kb.uuid"
              :value="kb.uuid"
            >
              {{ kb.name }} ({{ kb.document_count }} 篇文档)
            </option>
          </select>
        </label>
      </div>

      <div
        class="dropzone"
        :class="{ dragging: isDragging, hasFile: !!pendingFile }"
        @dragover="onDragOver"
        @dragleave="onDragLeave"
        @drop="onDrop"
      >
        <input
          ref="fileInput"
          type="file"
          :accept="allowedExtensions.join(',')"
          class="file-input"
          aria-label="选择文件"
          @change="handleFileSelect"
        >
        <div class="dropzone-content">
          <Upload :size="28" aria-hidden="true" />
          <p v-if="!pendingFile" class="dropzone-title">拖拽文件到此处，或点击选择文件</p>
          <p class="dropzone-hint">支持 .txt / .md / .pdf，上传后会自动解析、切分并写入向量库。</p>
          <div v-if="pendingFile" class="selected-file">
            <FileText :size="18" aria-hidden="true" />
            <span>{{ pendingFile.name }}</span>
            <span class="file-size">{{ formatSize(pendingFile.size) }}</span>
            <button
              type="button"
              class="clear-file"
              aria-label="移除文件"
              @click="pendingFile = null"
            >
              移除
            </button>
          </div>
        </div>
      </div>

      <button
        type="button"
        class="upload-button"
        :disabled="!pendingFile || uploadStatus === 'uploading'"
        @click="doUpload"
      >
        <Loader v-if="uploadStatus === 'uploading'" :size="16" class="spin" aria-hidden="true" />
        {{ uploadStatus === 'uploading' ? '上传中...' : '上传文档' }}
      </button>

      <p v-if="uploadStatus === 'success'" class="upload-msg success">
        <CheckCircle :size="16" aria-hidden="true" />
        上传成功，文档正在处理中。
      </p>
      <p v-if="uploadStatus === 'error'" class="upload-msg error">
        <AlertCircle :size="16" aria-hidden="true" />
        {{ uploadError }}
      </p>
    </section>

    <!-- Document List -->
    <section class="list-section" aria-label="文档列表">
      <div class="list-header">
        <div>
          <h2>已上传文档</h2>
          <p>就绪文档会参与检索；失败文档可删除后重新上传。</p>
        </div>
        <span class="list-count">共 {{ total }} 个</span>
      </div>

      <div v-if="loadStatus === 'loading'" class="list-state">
        <div
          v-for="n in 4"
          :key="n"
          class="skeleton-doc"
        >
          <SkeletonLoader
            width="28px"
            height="28px"
            shape="circle"
          />
          <div class="skeleton-doc-body">
            <SkeletonLoader
              width="60%"
              height="14px"
            />
            <SkeletonLoader
              width="35%"
              height="11px"
            />
          </div>
        </div>
      </div>

      <div v-else-if="loadStatus === 'error'" class="list-state error-state">
        <AlertCircle :size="20" aria-hidden="true" />
        <p>{{ loadError }}</p>
        <button type="button" @click="loadDocuments">重试</button>
      </div>

      <div v-else-if="isEmpty" class="list-state">
        <EmptyState
          :icon="FileText"
          title="暂无文档"
          description="上传知识文档后，AI 客服将能基于文档内容回答问题。"
        />
      </div>

      <div v-else class="doc-list">
        <article
          v-for="doc in documents"
          :key="doc.uuid"
          class="doc-card"
        >
          <div class="doc-main">
            <FileText :size="20" class="doc-icon" aria-hidden="true" />
            <div class="doc-info">
              <span class="doc-name">{{ doc.original_filename }}</span>
              <span class="doc-meta">
                {{ doc.file_type.toUpperCase() }}
                &middot;
                {{ formatSize(doc.file_size_bytes) }}
                &middot;
                {{ doc.chunk_count }} 个分块
              </span>
            </div>
          </div>
          <div class="doc-actions">
            <span
              class="status-badge"
              :class="statusClass(doc.status)"
            >
              <component
                :is="statusIcon(doc.status)"
                :size="14"
                :class="{ spin: doc.status === 'embedding' || doc.status === 'parsing' }"
                aria-hidden="true"
              />
              {{ statusLabel(doc.status) }}
            </span>
            <button
              v-if="isAdmin"
              type="button"
              class="delete-button"
              :disabled="deletingUuid === doc.uuid"
              aria-label="删除文档"
              title="删除文档"
              @click="doDelete(doc.uuid)"
            >
              <Loader v-if="deletingUuid === doc.uuid" :size="14" class="spin" aria-hidden="true" />
              <Trash2 v-else :size="14" aria-hidden="true" />
            </button>
          </div>
          <p v-if="doc.error_message" class="doc-error">
            {{ doc.error_message }}
          </p>
        </article>
      </div>

      <div v-if="hasMore || offset > 0" class="pagination">
        <button
          type="button"
          :disabled="offset === 0"
          @click="goToPage(Math.max(0, offset - PAGE_SIZE))"
        >
          上一页
        </button>
        <span>{{ Math.floor(offset / PAGE_SIZE) + 1 }} / {{ Math.ceil(total / PAGE_SIZE) || 1 }}</span>
        <button
          type="button"
          :disabled="!hasMore"
          @click="goToPage(offset + PAGE_SIZE)"
        >
          下一页
        </button>
      </div>
    </section>
  </main>
</template>

<style scoped>
.knowledge-page {
  max-width: 800px;
  margin: 0 auto;
  padding: 0;
}

.page-header {
  display: grid;
  gap: var(--space-1);
  margin-bottom: var(--space-5);
}

.page-header h1 {
  margin: 0;
  font-size: 1.1rem;
}

.page-header p {
  margin: 0;
  color: var(--color-text-muted);
  font-size: 0.85rem;
}

/* Upload */
.upload-section {
  display: grid;
  gap: var(--space-3);
  margin-bottom: var(--space-8);
  padding: var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
}

.kb-selector {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  padding-bottom: var(--space-3);
  border-bottom: 1px solid var(--color-border);
  font-size: 0.875rem;
  color: var(--color-text-muted);
}

.kb-select {
  margin-left: var(--space-1);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  padding: 2px var(--space-2);
  background: var(--color-canvas);
  color: var(--color-text);
  font: inherit;
  font-size: 0.875rem;
}

.dropzone {
  border: 2px dashed var(--color-border);
  border-radius: var(--radius-md);
  padding: var(--space-8);
  text-align: center;
  cursor: pointer;
  transition: border-color 120ms, background 120ms;
  position: relative;
}

.dropzone.dragging,
.dropzone:hover {
  border-color: var(--color-action);
  background: color-mix(in srgb, var(--color-action) 4%, transparent);
}

.dropzone.hasFile {
  border-style: solid;
  border-color: var(--color-action);
}

.file-input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
}

.dropzone-content {
  display: grid;
  gap: var(--space-2);
  place-items: center;
  color: var(--color-text-muted);
  pointer-events: none;
}

.dropzone-title {
  margin: 0;
  color: var(--color-text);
  font-weight: 700;
}

.dropzone-hint {
  max-width: 36rem;
  margin: 0;
  font-size: 0.8rem;
  line-height: 1.55;
}

.selected-file {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  color: var(--color-text);
  pointer-events: auto;
}

.file-size {
  color: var(--color-text-muted);
  font-size: 0.85rem;
}

.clear-file {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text-muted);
  padding: 2px var(--space-2);
  font-size: 0.8rem;
  cursor: pointer;
}

.upload-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  border: none;
  border-radius: var(--radius-sm);
  background: var(--color-action);
  color: #fff;
  padding: var(--space-2) var(--space-4);
  font-size: 0.9rem;
  cursor: pointer;
  min-height: 36px;
}

.upload-button:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.upload-button:not(:disabled):hover {
  background: var(--color-action-hover);
}

.upload-msg {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin: 0;
  font-size: 0.875rem;
}

.upload-msg.success {
  color: var(--color-success);
}

.upload-msg.error {
  color: var(--color-danger);
}

/* Document List */
.list-header {
  display: flex;
  align-items: end;
  justify-content: space-between;
  gap: var(--space-3);
  margin-bottom: var(--space-4);
}

.list-header h2 {
  margin: 0;
  font-size: 1rem;
}

.list-header p {
  margin: 4px 0 0;
  color: var(--color-text-muted);
  font-size: 0.85rem;
}

.list-count {
  flex-shrink: 0;
  padding: 3px var(--space-2);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text-muted);
  font-size: 0.875rem;
}

.list-state {
  display: grid;
  place-items: center;
  gap: var(--space-2);
  padding: var(--space-8);
  color: var(--color-text-muted);
  text-align: center;
}

.list-hint {
  font-size: 0.875rem;
  max-width: 320px;
}

.error-state {
  color: var(--color-danger);
}

.error-state button {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text);
  padding: var(--space-1) var(--space-4);
  cursor: pointer;
}

.doc-list {
  display: grid;
  gap: var(--space-2);
}

.doc-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: 0 1px 0 rgb(15 23 42 / 4%);
}

.doc-main {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-width: 0;
}

.doc-icon {
  color: var(--color-text-muted);
  flex-shrink: 0;
}

.doc-info {
  display: grid;
  gap: 2px;
  min-width: 0;
}

.doc-name {
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.doc-meta {
  font-size: 0.8rem;
  color: var(--color-text-muted);
}

.doc-actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  justify-content: flex-end;
  flex-shrink: 0;
}

.status-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 0.8rem;
  padding: 2px var(--space-2);
  border-radius: var(--radius-sm);
}

.status-ready {
  color: var(--color-success);
  background: color-mix(in srgb, var(--color-success) 12%, transparent);
}

.status-failed {
  color: var(--color-danger);
  background: color-mix(in srgb, var(--color-danger) 12%, transparent);
}

.status-pending {
  color: #8b6f00;
  background: color-mix(in srgb, #8b6f00 12%, transparent);
}

.delete-button {
  display: inline-grid;
  place-items: center;
  min-width: 32px;
  min-height: 32px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-danger);
  cursor: pointer;
}

.delete-button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.delete-button:not(:disabled):hover {
  background: color-mix(in srgb, var(--color-danger) 8%, transparent);
}

.doc-error {
  margin: 0;
  font-size: 0.8rem;
  color: var(--color-danger);
}

.skeleton-doc {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-3) var(--space-4);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
}

.skeleton-doc-body {
  display: grid;
  gap: 6px;
  flex: 1;
}

/* Pagination */
.pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-4);
  margin-top: var(--space-6);
}

.pagination button {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  color: var(--color-text);
  padding: var(--space-1) var(--space-3);
  font-size: 0.875rem;
  cursor: pointer;
}

.pagination button:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.pagination button:not(:disabled):hover {
  background: var(--color-canvas);
}

.pagination span {
  font-size: 0.875rem;
  color: var(--color-text-muted);
}

/* Utility */
.spin {
  animation: spin 0.9s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

@media (max-width: 600px) {
  .knowledge-page {
    padding: var(--space-4);
  }

  .doc-card {
    align-items: stretch;
    flex-direction: column;
    padding: var(--space-2) var(--space-3);
  }

  .page-header,
  .list-header {
    grid-template-columns: 1fr;
  }

  .page-header p {
    grid-column: auto;
    margin-top: 0;
  }
}
</style>
