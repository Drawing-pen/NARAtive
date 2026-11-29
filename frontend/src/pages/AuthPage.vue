<script setup>
import { computed, onBeforeUnmount, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { errorMessage } from '@/lib/api'
import { login, requestPasswordReset, resendCode, resetPassword, startRegistration, verifyRegistration } from '@/lib/auth'
import ContactButton from '@/components/ContactButton.vue'
import FieldError from '@/components/FieldError.vue'
import Logo from '@/components/Logo.vue'
import { describedBy, useFieldErrors } from '@/lib/validation'

const props = defineProps({ mode: { type: String, required: true } })

const route = useRoute()
const router = useRouter()

const isRegister = computed(() => props.mode === 'daftar')
const isForgot = computed(() => props.mode === 'lupa')
const name = ref('')
const email = ref('')
const password = ref('')
const showPassword = ref(false)
const busy = ref(false)
const error = ref('')
const step = ref('form')
const code = ref('')
const cooldown = ref(0)
const info = ref('')
let timer = null
const { errors, set: setErrors, clear: clearError } = useFieldErrors(['nama', 'email', 'sandi', 'kode'])

const inCodeStep = computed(() => (isRegister.value || isForgot.value) && step.value === 'code')

function startCooldown(seconds) {
  clearInterval(timer)
  cooldown.value = seconds
  timer = setInterval(() => {
    cooldown.value -= 1
    if (cooldown.value <= 0) clearInterval(timer)
  }, 1000)
}
onBeforeUnmount(() => clearInterval(timer))

const notice = computed(() => (route.query.expired ? 'Sesimu berakhir. Silakan masuk lagi.' : ''))

function nextPath() {
  const next = route.query.next
  return typeof next === 'string' && next.startsWith('/') && !next.startsWith('//') ? next : '/koleksi'
}

function validate() {
  const found = {}
  if (inCodeStep.value) {
    if (!/^\d{6}$/.test(code.value)) found.kode = 'Masukkan kode 6 angka dari emailmu.'
    if (isForgot.value && password.value.length < 8) found.sandi = 'Kata sandi minimal 8 karakter.'
    return found
  }
  if (isRegister.value && !name.value.trim()) found.nama = 'Username wajib diisi.'
  if (!email.value.trim()) found.email = 'Email wajib diisi.'
  if (isForgot.value) return found
  if (isRegister.value && password.value.length < 8) found.sandi = 'Kata sandi minimal 8 karakter.'
  else if (!password.value) found.sandi = 'Kata sandi wajib diisi.'
  return found
}

async function submit() {
  error.value = ''
  if (!setErrors(validate())) return
  busy.value = true
  try {
    if (inCodeStep.value) {
      if (isForgot.value) await resetPassword(email.value.trim(), code.value, password.value)
      else await verifyRegistration(email.value.trim(), code.value)
      router.replace(nextPath())
    } else if (isForgot.value) {
      const started = await requestPasswordReset(email.value.trim())
      step.value = 'code'
      code.value = ''
      password.value = ''
      info.value = ''
      startCooldown(started.resend_after)
    } else if (isRegister.value) {
      const started = await startRegistration(name.value.trim(), email.value.trim(), password.value)
      step.value = 'code'
      code.value = ''
      info.value = ''
      startCooldown(started.resend_after)
    } else {
      await login(email.value.trim(), password.value)
      router.replace(nextPath())
    }
  } catch (e) {
    const fallback = isForgot.value ? 'Gagal mengatur ulang kata sandi. Coba lagi.' : isRegister.value ? 'Pendaftaran gagal. Coba lagi.' : 'Gagal masuk. Coba lagi.'
    error.value = errorMessage(e, fallback)
    if (isForgot.value && !inCodeStep.value && e.response?.status === 404) {
      setErrors({ email: error.value })
      error.value = ''
      return
    }
    if (inCodeStep.value && !isForgot.value && (e.response?.status === 404 || (e.response?.status === 429 && /Mulai pendaftaran lagi/.test(error.value)))) backToForm(error.value)
  } finally {
    busy.value = false
  }
}

async function resend() {
  error.value = ''
  info.value = ''
  busy.value = true
  try {
    const started = await (isForgot.value ? requestPasswordReset : resendCode)(email.value.trim())
    code.value = ''
    info.value = 'Kode baru sudah dikirim.'
    startCooldown(started.resend_after)
  } catch (e) {
    error.value = errorMessage(e, 'Gagal mengirim ulang kode. Coba lagi.')
  } finally {
    busy.value = false
  }
}

function backToForm(message = '') {
  step.value = 'form'
  code.value = ''
  info.value = ''
  clearError()
  clearInterval(timer)
  cooldown.value = 0
  error.value = message
}

const otherRoute = computed(() => ({ name: isRegister.value || isForgot.value ? 'login' : 'register', query: route.query }))
</script>

<template>
  <div class="grid min-h-screen place-items-center px-4 py-10">
    <div class="w-full max-w-md space-y-6">
      <RouterLink :to="{ name: 'home' }" aria-label="NARAtive, ke beranda" class="mx-auto block w-fit">
        <Logo mark />
      </RouterLink>

      <section class="card p-6 sm:p-8">
        <div class="space-y-1">
          <p class="eyebrow">{{ inCodeStep ? 'Verifikasi email' : isForgot ? 'Lupa kata sandi' : isRegister ? 'Akun baru' : 'Selamat datang kembali' }}</p>
          <h1 class="text-3xl font-semibold">{{ isForgot ? 'Atur ulang kata sandi' : inCodeStep ? 'Masukkan kode' : isRegister ? 'Daftar' : 'Masuk' }}</h1>
          <p v-if="inCodeStep && isForgot" class="text-[15px] text-muted">
            Jika email terdaftar, kode 6 angka sudah dikirim ke <strong class="text-navy">{{ email.trim() }}</strong>. Kode berlaku 10 menit.
          </p>
          <p v-else-if="inCodeStep" class="text-[15px] text-muted">
            Kami mengirim kode 6 angka ke <strong class="text-navy">{{ email.trim() }}</strong>. Kode berlaku 10 menit.
          </p>
          <p v-else-if="isForgot" class="text-[15px] text-muted">
            Masukkan email akunmu. Kami akan mengirim kode 6 angka untuk membuat kata sandi baru.
          </p>
          <p v-else class="text-[15px] text-muted">
            {{ isRegister ? 'Buat akun untuk menyimpan koleksi dan hasil analisis e-book-mu.' : 'Masuk untuk membuka koleksi dan hasil analisis e-book-mu.' }}
          </p>
        </div>

        <p v-if="notice" class="mt-4 rounded-lg bg-amber/25 px-3 py-2 text-sm text-navy" role="status">{{ notice }}</p>

        <form class="mt-6 space-y-4" novalidate @submit.prevent="submit">
          <div v-if="inCodeStep" class="space-y-1.5">
            <label for="kode" class="text-sm font-semibold text-navy">Kode verifikasi</label>
            <div class="relative">
              <Icon icon="lucide:shield-check" class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" />
              <input
                id="kode"
                v-model="code"
                :aria-invalid="Boolean(errors.kode)"
                :aria-describedby="describedBy(errors, 'kode')"
                class="input tracking-[0.4em]"
                type="text"
                inputmode="numeric"
                autocomplete="one-time-code"
                maxlength="6"
                placeholder="000000"
                @input="clearError('kode')"
              />
            </div>
            <FieldError field="kode" :message="errors.kode" />
            <div class="flex flex-wrap items-center justify-between gap-2 text-sm">
              <button type="button" class="font-semibold text-navy underline decoration-amber decoration-2 underline-offset-4 disabled:cursor-not-allowed disabled:no-underline disabled:opacity-50" :disabled="busy || cooldown > 0" @click="resend">
                {{ cooldown > 0 ? `Kirim ulang kode (${cooldown} dtk)` : 'Kirim ulang kode' }}
              </button>
              <button type="button" class="text-muted hover:text-navy" :disabled="busy" @click="backToForm()">{{ isForgot ? 'Ubah email' : 'Ubah email atau data' }}</button>
            </div>
          </div>

          <div v-if="isRegister && !inCodeStep" class="space-y-1.5">
            <label for="nama" class="text-sm font-semibold text-navy">Username</label>
            <div class="relative">
              <Icon icon="lucide:user" class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" />
              <input id="nama" v-model="name" class="input" type="text" autocomplete="name" maxlength="50" placeholder="Username" :aria-invalid="Boolean(errors.nama)" :aria-describedby="describedBy(errors, 'nama')" @input="clearError('nama')" />
            </div>
            <FieldError field="nama" :message="errors.nama" />
          </div>

          <div v-if="!inCodeStep" class="space-y-1.5">
            <label for="email" class="text-sm font-semibold text-navy">Email</label>
            <div class="relative">
              <Icon icon="lucide:mail" class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" />
              <input id="email" v-model="email" class="input" type="email" autocomplete="email" inputmode="email" placeholder="kamu@gmail.com" :aria-invalid="Boolean(errors.email)" :aria-describedby="describedBy(errors, 'email')" @input="clearError('email')" />
            </div>
            <FieldError field="email" :message="errors.email" />
          </div>

          <div v-if="isForgot ? inCodeStep : !inCodeStep" class="space-y-1.5">
            <label for="sandi" class="text-sm font-semibold text-navy">{{ isForgot ? 'Kata sandi baru' : 'Kata sandi' }}</label>
            <div class="relative">
              <Icon icon="lucide:lock" class="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted" />
              <input
                id="sandi"
                v-model="password"
                :aria-invalid="Boolean(errors.sandi)"
                :aria-describedby="describedBy(errors, 'sandi')"
                class="input !pr-11"
                :type="showPassword ? 'text' : 'password'"
                :autocomplete="isRegister || isForgot ? 'new-password' : 'current-password'"
                maxlength="72"
                :placeholder="isRegister || isForgot ? 'Minimal 8 karakter' : 'Kata sandimu'"
                @input="clearError('sandi')"
              />
              <button
                type="button"
                class="icon-btn absolute top-1/2 right-1 -translate-y-1/2"
                :aria-label="showPassword ? 'Sembunyikan kata sandi' : 'Tampilkan kata sandi'"
                :aria-pressed="showPassword"
                @click="showPassword = !showPassword"
              >
                <Icon :icon="showPassword ? 'lucide:eye-off' : 'lucide:eye'" class="size-4" />
              </button>
            </div>
            <FieldError field="sandi" :message="errors.sandi" />
            <p v-if="!isRegister && !isForgot" class="text-right text-sm">
              <RouterLink :to="{ name: 'forgot', query: route.query }" class="font-semibold text-navy underline decoration-amber decoration-2 underline-offset-4">
                Lupa kata sandi?
              </RouterLink>
            </p>
          </div>

          <p v-if="info" class="rounded-lg bg-lavender/20 px-3 py-2 text-sm text-navy" role="status">{{ info }}</p>

          <p v-if="error" class="flex items-start gap-2 rounded-lg bg-danger/10 px-3 py-2 text-sm text-danger" role="alert">
            <Icon icon="lucide:circle-alert" class="mt-0.5 size-4 shrink-0" />
            <span>{{ error }}</span>
          </p>

          <button type="submit" class="btn btn-primary w-full" :disabled="busy">
            <Icon v-if="busy" icon="lucide:loader-circle" class="size-4 animate-spin" />
            {{ busy ? 'Memproses…' : inCodeStep ? (isForgot ? 'Atur ulang kata sandi' : 'Verifikasi dan daftar') : isForgot ? 'Kirim kode' : isRegister ? 'Kirim kode verifikasi' : 'Masuk' }}
          </button>
        </form>

        <p class="mt-6 text-center text-sm text-muted">
          {{ isForgot ? 'Ingat kata sandimu?' : isRegister ? 'Sudah punya akun?' : 'Belum punya akun?' }}
          <RouterLink :to="otherRoute" class="font-semibold text-navy underline decoration-amber decoration-2 underline-offset-4">
            {{ isRegister || isForgot ? 'Masuk' : 'Daftar' }}
          </RouterLink>
        </p>
      </section>

      <p class="flex justify-center">
        <ContactButton label="Kendala masuk atau daftar? Hubungi via WhatsApp" topic="kendala masuk atau daftar akun" />
      </p>

      <p class="text-center text-sm">
        <RouterLink :to="{ name: 'home' }" class="inline-flex items-center gap-1.5 text-muted hover:text-navy">
          <Icon icon="lucide:arrow-left" class="size-4" />
          Kembali ke beranda
        </RouterLink>
      </p>
    </div>
  </div>
</template>