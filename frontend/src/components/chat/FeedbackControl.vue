<script setup lang="ts">
import { ref } from 'vue'
import type { CreateFeedbackInput, FeedbackCategory } from '@/types/chat'

defineProps<{
  disabled: boolean
  submitted: boolean
}>()

const emit = defineEmits<{ submit: [input: CreateFeedbackInput] }>()

const rating = ref(5)
const category = ref<FeedbackCategory>('helpful')
const comment = ref('')

function submit(): void {
  emit('submit', {
    rating: rating.value,
    category: category.value,
    comment: comment.value.trim() || null,
    citation_id: null,
  })
}
</script>

<template>
  <form
    class="feedback"
    @submit.prevent="submit"
  >
    <label>
      Rating
      <select
        v-model.number="rating"
        :disabled="disabled || submitted"
      >
        <option
          v-for="value in [5, 4, 3, 2, 1]"
          :key="value"
          :value="value"
        >{{ value }}</option>
      </select>
    </label>
    <label>
      Category
      <select
        v-model="category"
        :disabled="disabled || submitted"
      >
        <option value="helpful">Helpful</option>
        <option value="not_helpful">Not helpful</option>
        <option value="incorrect">Incorrect</option>
        <option value="unsafe">Unsafe</option>
        <option value="missing_citation">Missing citation</option>
        <option value="other">Other</option>
      </select>
    </label>
    <label class="comment">
      Comment
      <textarea
        v-model="comment"
        maxlength="2000"
        rows="2"
        :disabled="disabled || submitted"
      />
    </label>
    <button
      type="submit"
      :disabled="disabled || submitted"
    >
      {{ submitted ? 'Feedback sent' : 'Submit feedback' }}
    </button>
  </form>
</template>

<style scoped>
.feedback {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr)) auto;
  gap: var(--space-2);
  align-items: end;
  margin-top: var(--space-3);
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
  color: var(--color-text);
}

button {
  min-height: 36px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  background: var(--color-canvas);
  color: var(--color-text);
}
</style>
