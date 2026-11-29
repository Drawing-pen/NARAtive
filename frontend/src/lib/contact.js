const DEFAULT_NUMBER = '08998361384'
const DEFAULT_NAME = 'Rana, pengembang NARAtive'

export function normalizeNumber(raw) {
  const digits = String(raw ?? '').replace(/\D/g, '')
  if (!digits) return ''
  if (digits.startsWith('0')) return `62${digits.slice(1)}`
  if (digits.startsWith('8')) return `62${digits}`
  return digits
}

export const contactName = () => import.meta.env.VITE_CONTACT_NAME || DEFAULT_NAME
export const contactNumber = () => normalizeNumber(import.meta.env.VITE_CONTACT_WA || DEFAULT_NUMBER)

export function chatText(topic = '', page = '') {
  const lines = ['Halo, saya pengguna NARAtive dan butuh bantuan.', '']
  if (page) lines.push(`Halaman: ${page}`)
  lines.push(`Kendala: ${topic || '(tuliskan kendalamu di sini)'}`, '', 'Terima kasih.')
  return lines.join('\n')
}

export function whatsappLink(topic = '', page = '') {
  const number = contactNumber()
  if (!number) return ''
  return `https://wa.me/${number}?text=${encodeURIComponent(chatText(topic, page))}`
}

export function stampPage(event, topic = '') {
  event.currentTarget.href = whatsappLink(topic, typeof window === 'undefined' ? '' : window.location.pathname)
}
