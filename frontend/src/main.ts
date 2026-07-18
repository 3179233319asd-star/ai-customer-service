import { createApp } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import { router } from './router'
import { installAuthTransport, useAuthStore } from './stores/auth'
import './styles/tokens.css'
import './styles/animations.css'
import './styles/base.css'

const app = createApp(App)
const pinia = createPinia()

app.use(pinia)
useAuthStore().hydrate()
installAuthTransport(() => {
  if (router.currentRoute.value.path !== '/login') {
    void router.replace({ path: '/login', query: { redirect: router.currentRoute.value.fullPath } })
  }
})
app.use(router)
app.mount('#app')
