<script setup lang="ts">
defineProps<{
  width?: string
  height?: string
  shape?: 'rect' | 'circle' | 'text'
}>()
</script>

<template>
  <span
    class="skeleton"
    :class="shape ?? 'rect'"
    :style="{ width: width || '100%', height: height || '16px' }"
    role="status"
    aria-label="加载中"
  />
</template>

<style scoped>
.skeleton {
  display: block;
  border-radius: var(--radius-sm);
  background: linear-gradient(
    90deg,
    var(--color-canvas) 25%,
    var(--color-surface) 50%,
    var(--color-canvas) 75%
  );
  background-size: 200% 100%;
  animation: shimmer 1.5s infinite;
}

.skeleton.circle {
  border-radius: 50%;
}

.skeleton.text {
  border-radius: var(--radius-sm);
}

/* For dark sections where surface is not white */
@media (prefers-color-scheme: dark) {
  .skeleton {
    background: linear-gradient(
      90deg,
      rgb(30 41 59 / 40%) 25%,
      rgb(51 65 85 / 25%) 50%,
      rgb(30 41 59 / 40%) 75%
    );
    background-size: 200% 100%;
  }
}
</style>
