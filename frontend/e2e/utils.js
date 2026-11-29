import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'

export const API = 'http://localhost:8765'
export const PASSWORD = 'sandi-uji-123'
export const CRON_SECRET = 'rahasia-e2e'
const DATA = resolve('e2e/.data')
export const fixture = (name) => resolve(DATA, 'fixtures', name)

let counter = 0
export function unique(label = 'uji') {
  counter += 1
  return `${label}${Date.now().toString(36)}${counter}`
}

export function mailsTo(email) {
  const file = resolve(DATA, 'outbox.jsonl')
  if (!existsSync(file)) return []
  return readFileSync(file, 'utf8')
    .split('\n')
    .filter(Boolean)
    .map((line) => JSON.parse(line))
    .filter((mail) => mail.to === email)
}

export async function waitMail(email, subjectPart, { after = 0, timeout = 20_000 } = {}) {
  const until = Date.now() + timeout
  while (Date.now() < until) {
    const found = mailsTo(email).filter((m) => m.subject.includes(subjectPart))
    if (found.length > after) return found[found.length - 1]
    await new Promise((done) => setTimeout(done, 300))
  }
  throw new Error(`Email "${subjectPart}" untuk ${email} tidak masuk dalam ${timeout} ms`)
}

export const codeOf = (mail) => /(?<!\d)(\d{6})(?!\d)/.exec(mail.body)[1]

export async function registerByApi(request, email, name = 'Penguji') {
  const started = await request.post(`${API}/auth/register`, { data: { name, email, password: PASSWORD } })
  if (started.status() !== 202) throw new Error(`Daftar gagal: ${started.status()}`)
  const mail = await waitMail(email, 'Kode verifikasi')
  const verified = await request.post(`${API}/auth/register/verify`, { data: { email, code: codeOf(mail) } })
  if (verified.status() !== 201) throw new Error(`Verifikasi gagal: ${verified.status()}`)
  return (await verified.json()).access_token
}

export async function newUser(request, label = 'uji') {
  const email = `${unique(label)}@example.com`
  await registerByApi(request, email)
  return email
}

export async function signIn(page, email, password = PASSWORD) {
  await page.goto('/masuk')
  await page.locator('#email').fill(email)
  await page.locator('#sandi').fill(password)
  await page.getByRole('button', { name: 'Masuk', exact: true }).click()
}

export async function signInAndWait(page, email, password = PASSWORD) {
  await signIn(page, email, password)
  await page.waitForURL('**/koleksi')
}

export async function tokenOf(request, email, password = PASSWORD) {
  const res = await request.post(`${API}/auth/login`, { data: { email, password } })
  return (await res.json()).access_token
}

export async function uploadBook(page, name) {
  await page.goto('/koleksi')
  await page.locator('input[type=file]').setInputFiles(fixture(name))
}
