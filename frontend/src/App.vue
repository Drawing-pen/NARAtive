<script setup>
import { onBeforeUnmount, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { refreshUser } from '@/lib/auth'
import Header from '@/components/Header.vue'
import Footer from '@/components/Footer.vue'
import FloatingActions from '@/components/FloatingActions.vue'
import OfflineBanner from '@/components/OfflineBanner.vue'
import { watchNetwork } from '@/lib/network'
import UpgradeDialog from '@/components/UpgradeDialog.vue'

const route = useRoute()
let stopWatching = () => {}
onMounted(() => {
  stopWatching = watchNetwork()
  refreshUser()
})
onBeforeUnmount(() => stopWatching())
</script>

<template>
  <div class="flex min-h-screen flex-col">
    <Header v-if="!route.meta.bare" />
    <main class="flex-1">
      <RouterView v-slot="{ Component }">
        <Transition name="page" mode="out-in">
          <component :is="Component" />
        </Transition>
      </RouterView>
    </main>
    <Footer v-if="!route.meta.bare" />
    <OfflineBanner />
    <FloatingActions />
    <UpgradeDialog />
  </div>
</template>