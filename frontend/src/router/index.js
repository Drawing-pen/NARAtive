import { createRouter, createWebHistory } from 'vue-router'
import { isAdmin, isLoggedIn } from '@/lib/auth'
import { PAGE_FAILED_MESSAGE, isChunkError, network } from '@/lib/network'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    // Situs: Beranda, Koleksi, Berlangganan
    { path: '/', name: 'home', component: () => import('@/pages/HomePage.vue') },
    { path: '/koleksi', name: 'library', component: () => import('@/pages/KoleksiPage.vue'), meta: { requiresAuth: true } },
    { path: '/profil', name: 'profile', component: () => import('@/pages/ProfilPage.vue'), meta: { requiresAuth: true } },
    { path: '/berlangganan', name: 'plans', component: () => import('@/pages/BerlanggananPage.vue') },
    {
      path: '/seri/:id',
      component: () => import('@/pages/SeriSidebar.vue'),
      props: true,
      meta: { bare: true, requiresAuth: true },
      children: [
        { path: '', name: 'whole', component: () => import('@/pages/BukuUtuhPage.vue'), props: true },
        { path: 'baca', name: 'whole-reader', component: () => import('@/pages/ReadingModePage.vue'), props: (route) => ({ series: route.params.id }) },
        { path: 'rangkuman', name: 'whole-summary', component: () => import('@/pages/WholeSummaryPage.vue'), props: true },
        { path: 'tokoh', name: 'whole-characters', component: () => import('@/pages/TokohPage.vue'), props: (route) => ({ id: route.params.id, series: true }) },
        { path: 'relasi', name: 'whole-relations', component: () => import('@/pages/RelasiPage.vue'), props: (route) => ({ id: route.params.id, series: true }) },
      ],
    },
    { path: '/kebijakan-privasi', name: 'privacy', component: () => import('@/pages/KebijakanPrivasiPage.vue') },
    { path: '/admin', name: 'admin', component: () => import('@/pages/AdminPage.vue'), meta: { requiresAuth: true, requiresAdmin: true } },
    { path: '/invoice/:orderId', name: 'invoice', component: () => import('@/pages/InvoicePage.vue'), props: true, meta: { requiresAuth: true } },
    { path: '/bayar', name: 'checkout', component: () => import('@/pages/BayarPage.vue'), meta: { requiresAuth: true } },
    { path: '/bayar/:orderId', name: 'order', component: () => import('@/pages/BayarPage.vue'), props: true, meta: { requiresAuth: true } },

    { path: '/masuk', name: 'login', component: () => import('@/pages/AuthPage.vue'), props: { mode: 'masuk' }, meta: { bare: true, guest: true } },
    { path: '/lupa-sandi', name: 'forgot', component: () => import('@/pages/AuthPage.vue'), props: { mode: 'lupa' }, meta: { bare: true, guest: true } },
    { path: '/daftar', name: 'register', component: () => import('@/pages/AuthPage.vue'), props: { mode: 'daftar' }, meta: { bare: true, guest: true } },

    // Ruang kerja satu buku
    {
      path: '/buku/:id',
      component: () => import('@/pages/Sidebar.vue'),
      props: true,
      meta: { bare: true, requiresAuth: true },
      children: [
        { path: '', name: 'document', component: () => import('@/pages/HasilAnalisisPage.vue'), props: true },
        { path: 'baca', name: 'reader', component: () => import('@/pages/ReadingModePage.vue'), props: true },
        { path: 'rangkuman', name: 'summary', component: () => import('@/pages/SummaryPage.vue'), props: true },
        { path: 'tokoh', name: 'characters', component: () => import('@/pages/TokohPage.vue'), props: true },
        { path: 'relasi', name: 'relations', component: () => import('@/pages/RelasiPage.vue'), props: true },
        { path: 'sensitivitas', name: 'sensitivity', component: () => import('@/pages/SensitivitasPage.vue'), props: true },
      ],
    },
    { path: '/dokumen/:id', redirect: (to) => `/buku/${to.params.id}` },
    { path: '/dokumen/:id/baca', redirect: (to) => `/buku/${to.params.id}/baca` },

    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/pages/NotFoundPage.vue') },
  ],
})

router.beforeEach((to) => {
  if (to.matched.some((r) => r.meta.requiresAuth) && !isLoggedIn()) {
    return { name: 'login', query: { next: to.fullPath } }
  }
  if (to.meta.requiresAdmin && !isAdmin()) return { name: 'home' }
  if (to.meta.guest && isLoggedIn()) return { name: 'library' }
})

router.onError((error) => {
  if (isChunkError(error)) network.notice = PAGE_FAILED_MESSAGE
})

router.afterEach(() => {
  network.notice = ''
})

export default router