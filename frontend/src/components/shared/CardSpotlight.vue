<script setup lang="ts">
import { computed, ref } from 'vue'

const props = withDefaults(
  defineProps<{
    gradientSize?: number
    gradientColor?: string
    gradientOpacity?: number
  }>(),
  {
    gradientSize: 200,
    gradientColor: '#087e8b',
    gradientOpacity: 0.15,
  },
)

const mouseX = ref(-props.gradientSize * 10)
const mouseY = ref(-props.gradientSize * 10)

function handleMouseMove(e: MouseEvent) {
  const target = e.currentTarget as HTMLElement
  const rect = target.getBoundingClientRect()
  mouseX.value = e.clientX - rect.left
  mouseY.value = e.clientY - rect.top
}

function handleMouseLeave() {
  mouseX.value = -props.gradientSize * 10
  mouseY.value = -props.gradientSize * 10
}

const backgroundStyle = computed(() => {
  return `radial-gradient(circle at ${mouseX.value}px ${mouseY.value}px, ${props.gradientColor} 0%, transparent 70%)`
})
</script>

<template>
  <div
    class="card-spotlight"
    @mousemove="handleMouseMove"
    @mouseleave="handleMouseLeave"
  >
    <div class="card-spotlight-content">
      <slot />
    </div>
    <div
      class="card-spotlight-glow"
      :style="{
        background: backgroundStyle,
        opacity: gradientOpacity,
      }"
    />
  </div>
</template>

<style scoped>
.card-spotlight {
  position: relative;
  overflow: hidden;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border);
  background: var(--color-surface);
}

.card-spotlight-content {
  position: relative;
  z-index: 10;
}

.card-spotlight-glow {
  position: absolute;
  inset: 0;
  border-radius: var(--radius-md);
  pointer-events: none;
  opacity: 0;
  transition: opacity 300ms ease;
}

.card-spotlight:hover .card-spotlight-glow {
  opacity: v-bind('gradientOpacity');
}
</style>
