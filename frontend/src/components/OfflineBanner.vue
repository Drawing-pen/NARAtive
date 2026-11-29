<script setup>
import { network, dismissNotice } from '@/lib/network'
</script>

<template>
  <div class="pointer-events-none fixed inset-x-0 top-0 z-[60] flex flex-col items-center gap-2 px-3 pt-3" data-test="network-banners">
    <p
      v-if="!network.online"
      data-test="offline"
      role="alert"
      class="pointer-events-auto flex max-w-xl items-start gap-2 rounded-xl border border-amber bg-amber/95 px-4 py-2.5 text-sm font-semibold text-navy shadow-lg"
    >
      <Icon icon="lucide:wifi-off" class="mt-0.5 size-4 shrink-0" />
      Tidak ada koneksi internet. Beberapa halaman dan tombol belum bisa dipakai sampai koneksi kembali.
    </p>
    <p
      v-else-if="network.justBack"
      data-test="back-online"
      role="status"
      class="pointer-events-auto flex max-w-xl items-center gap-2 rounded-xl border border-line bg-white px-4 py-2.5 text-sm font-semibold text-navy shadow-lg"
    >
      <Icon icon="lucide:wifi" class="size-4 shrink-0" />
      Koneksi kembali.
    </p>
    <p
      v-if="network.notice"
      data-test="notice"
      role="alert"
      class="pointer-events-auto flex max-w-xl items-start gap-2 rounded-xl border border-danger/40 bg-white px-4 py-2.5 text-sm text-danger shadow-lg"
    >
      <Icon icon="lucide:circle-alert" class="mt-0.5 size-4 shrink-0" />
      <span class="flex-1">{{ network.notice }}</span>
      <button type="button" data-test="dismiss-notice" class="icon-btn !size-6" aria-label="Tutup pemberitahuan" @click="dismissNotice">
        <Icon icon="lucide:x" class="size-4" />
      </button>
    </p>
  </div>
</template>
