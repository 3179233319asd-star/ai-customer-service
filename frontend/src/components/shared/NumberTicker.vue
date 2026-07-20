<script setup lang="ts">
import { TransitionPresets, useElementVisibility, useTransition } from '@vueuse/core'
import { computed, ref, watch } from 'vue'

type TransitionKey = keyof typeof TransitionPresets

const props = withDefaults(
  defineProps<{
    value?: number
    direction?: 'up' | 'down'
    duration?: number
    delay?: number
    decimalPlaces?: number
    transition?: TransitionKey
  }>(),
  {
    value: 0,
    direction: 'up',
    delay: 0,
    duration: 1000,
    decimalPlaces: 0,
    transition: 'easeOutCubic',
  },
)

const spanRef = ref<HTMLSpanElement>()
const transitionValue = ref(props.direction === 'down' ? props.value : 0)

const transitionOutput = useTransition(transitionValue, {
  delay: props.delay,
  duration: props.duration,
  transition: TransitionPresets[props.transition],
})

const output = computed(() => {
  const fixed = Number(transitionOutput.value.toFixed(props.decimalPlaces))
  if (props.decimalPlaces === 0) return Math.round(fixed).toLocaleString('zh-CN')
  return fixed.toLocaleString('zh-CN', {
    minimumFractionDigits: props.decimalPlaces,
    maximumFractionDigits: props.decimalPlaces,
  })
})

const isInView = useElementVisibility(spanRef, { threshold: 0 })
const hasBeenInView = ref(false)

const stopWatcher = watch(
  isInView,
  (visible) => {
    if (visible && !hasBeenInView.value) {
      hasBeenInView.value = true
      transitionValue.value = props.direction === 'down' ? 0 : props.value
      stopWatcher()
    }
  },
  { immediate: true },
)

watch(
  () => props.value,
  (newVal) => {
    if (hasBeenInView.value) {
      transitionValue.value = props.direction === 'down' ? 0 : newVal
    }
  },
)
</script>

<template>
  <span ref="spanRef" class="number-ticker">{{ output }}</span>
</template>

<style scoped>
.number-ticker {
  display: inline-block;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.02em;
}
</style>
