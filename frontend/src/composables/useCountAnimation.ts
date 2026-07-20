import { ref, onMounted, watch } from 'vue'

export function useCountAnimation(targetRef: () => number, durationMs = 800) {
  const display = ref(0)

  let rafId: number | null = null

  function animate(from: number, to: number): void {
    if (rafId !== null) {
      cancelAnimationFrame(rafId)
    }

    const start = performance.now()

    function easeOutExpo(t: number): number {
      return t === 1 ? 1 : 1 - Math.pow(2, -10 * t)
    }

    function step(now: number): void {
      const elapsed = now - start
      const progress = Math.min(elapsed / durationMs, 1)
      const eased = easeOutExpo(progress)
      const current = from + (to - from) * eased

      display.value = to >= from ? Math.min(current, to) : Math.max(current, to)

      if (progress < 1) {
        rafId = requestAnimationFrame(step)
      } else {
        display.value = to
        rafId = null
      }
    }

    rafId = requestAnimationFrame(step)
  }

  onMounted(() => {
    animate(0, targetRef())
  })

  watch(targetRef, (next, prev) => {
    animate(prev ?? 0, next)
  })

  return { display }
}
