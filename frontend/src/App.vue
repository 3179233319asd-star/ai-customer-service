<template>
  <RouterView />
  <ToastProvider />
</template>

<script setup lang="ts">
import ToastProvider from '@/components/shared/ToastProvider.vue'
</script>
