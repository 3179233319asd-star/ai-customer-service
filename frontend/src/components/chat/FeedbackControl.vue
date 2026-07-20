<script setup lang="ts">
import { ref } from 'vue'
import type { CreateFeedbackInput, FeedbackCategory } from '@/types/chat'

defineProps<{
  disabled: boolean
  submitted: boolean
}>()

const emit = defineEmits<{ submit: [input: CreateFeedbackInput] }>()

const expanded = ref(false)
const rating = ref(5)
const category = ref<FeedbackCategory>('helpful')
const comment = ref('')

function toggle(): void {
  expanded.value = !expanded.value
}

function submit(): void {
  emit('submit', {
    rating: rating.value,
    category: category.value,
    comment: comment.value.trim() || null,
    citation_id: null,
  })
  expanded.value = false
}
</script>

<template>
  <div class="feedback">
    <button
      v-if="!expanded && !submitted"
      type="button"
      class="trigger"
      :disabled="disabled"
      @click="toggle"
    >
      对这条回答评分
    </button>
    <span v-else-if="submitted" class="done-label">已评价</span>

    <form
      v-if="expanded && !submitted"
      class="form"
      @submit.prevent="submit"
    >
      <div class="row">
        <label>
          评分
          <select v-model.number="rating" :disabled="disabled">
            <option v-for="v in [5,4,3,2,1]" :key="v" :value="v">{{ v }}</option>
          </select>
        </label>
        <label>
          分类
          <select v-model="category" :disabled="disabled">
            <option value="helpful">有帮助</option>
            <option value="not_helpful">没有帮助</option>
            <option value="incorrect">不正确</option>
            <option value="unsafe">不安全</option>
            <option value="missing_citation">缺少引用</option>
            <option value="other">其他</option>
          </select>
        </label>
      </div>
      <label class="comment">
        备注
        <textarea v-model="comment" maxlength="2000" rows="2" :disabled="disabled" />
      </label>
      <div class="actions">
        <button type="submit" :disabled="disabled">提交</button>
        <button type="button" class="cancel" @click="expanded = false">取消</button>
      </div>
    </form>
  </div>
</template>

<style scoped>
.feedback {
  margin-top: var(--space-2);
}

.trigger {
  border: none;
  background: none;
  color: var(--color-text-muted);
  font-size: 0.8rem;
  cursor: pointer;
  padding: 0;
  transition: color 120ms;
}

.trigger:hover {
  color: var(--color-action);
}

.done-label {
  font-size: 0.8rem;
  color: var(--color-success);
}

.form {
  display: grid;
  gap: var(--space-2);
  padding: var(--space-3);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  box-shadow: 0 1px 4px rgb(15 23 42 / 6%);
}

.row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-2);
}

label {
  display: grid;
  gap: var(--space-1);
  color: var(--color-text-muted);
  font-size: 0.78rem;
}

.comment {
  grid-column: 1 / -1;
}

select,
textarea {
  min-width: 0;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  padding: var(--space-2);
  background: var(--color-canvas);
  color: var(--color-text);
  font: inherit;
}

.actions {
  display: flex;
  gap: var(--space-2);
}

.actions button {
  border: none;
  border-radius: var(--radius-sm);
  padding: var(--space-1) var(--space-3);
  background: var(--color-canvas);
  color: var(--color-text);
  font-size: 0.85rem;
  cursor: pointer;
  transition: background 120ms;
}

.actions button[type="submit"] {
  background: var(--color-action);
  color: #fff;
}

.actions button[type="submit"]:hover {
  background: var(--color-action-hover);
}

.actions .cancel {
  color: var(--color-text-muted);
}

.actions .cancel:hover {
  background: var(--color-border);
}
</style>
