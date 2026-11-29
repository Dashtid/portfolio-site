import { describe, it, expect, vi, beforeEach } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'
import { mount, flushPromises, type VueWrapper } from '@vue/test-utils'
import { createTestingPinia } from '@pinia/testing'
import { createRouter, createWebHistory, type Router } from 'vue-router'
import AdminCv from '@/views/admin/AdminCv.vue'
import api from '@/api/client'

// AdminCv edits the admin-only CV profile + private contact, previews the
// assembled CV, and prints / downloads it. The backend is mocked at the
// api-client boundary.

vi.mock('@/api/client', () => ({
  default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }
}))

const mockToast = { success: vi.fn(), error: vi.fn(), info: vi.fn(), warning: vi.fn() }
vi.mock('@/composables/useToast', () => ({ useToast: () => mockToast }))

const profileFixture = () => ({
  id: 1,
  name: 'David Dashti',
  label: 'Product & Application Security Engineer',
  summary: 'Security engineer.',
  focus: 'Cloud security.',
  location_city: 'Stockholm',
  location_region: 'Stockholm',
  location_country: 'SE',
  url: 'https://dashti.se',
  linkedin_url: 'https://www.linkedin.com/in/david-dashti/',
  github_url: 'https://github.com/Dashtid',
  languages: [{ language: 'Swedish', fluency: 'Native' }],
  other_items: ['B-körkort (category B driving licence)'],
  email: '',
  phone: '',
  personnummer: ''
})

const exportFixture = () => ({
  basics: {
    name: 'David Dashti',
    label: 'Product & Application Security Engineer',
    email: '',
    phone: '',
    url: 'https://dashti.se',
    summary: 'Security engineer.',
    focus: 'Cloud security.',
    location: { city: 'Stockholm', region: 'Stockholm', countryCode: 'SE' },
    profiles: []
  },
  work: [],
  education: [],
  certificates: [],
  skills: [],
  languages: [{ language: 'Swedish', fluency: 'Native' }]
})

const serveCvData = (url: string) =>
  Promise.resolve({ data: url.endsWith('/export') ? exportFixture() : profileFixture() })

// Two 409 details the export answers with when the summary has a placeholder
// it cannot fill in (backend/app/services/cv_placeholders.py).
const UNKNOWN_PLACEHOLDER =
  'The CV summary uses an unknown placeholder {merged_pr}. The known placeholders are ' +
  '{merged_prs}, {merged_projects}, {security_merged_prs}, {security_tools}; correct it or ' +
  'remove it from the summary.'
const NO_MERGED_PRS =
  'The CV summary uses {merged_prs}, but the open-source data holds no merged pull requests ' +
  'yet. Refresh it in /admin/oss, or remove the placeholder from the summary.'

// GET /export rejects the way the api client does on an HTTP error, with the
// FastAPI detail under response.data; GET /profile still loads.
const failExport = (detail: string): void => {
  vi.mocked(api.get).mockImplementation((url: string) =>
    url.endsWith('/export')
      ? Promise.reject({
          isAxiosError: true,
          message: 'Request failed with status code 409',
          response: { status: 409, data: { detail } }
        })
      : Promise.resolve({ data: profileFixture() })
  )
}

const buttonNamed = (wrapper: VueWrapper, name: string): HTMLButtonElement =>
  wrapper.findAll('button').find(b => b.text().includes(name))!.element as HTMLButtonElement

const REPO_ROOT = path.resolve(__dirname, '../../../../..')
const CV_PLACEHOLDERS = path.join(REPO_ROOT, 'backend/app/services/cv_placeholders.py')

/** The placeholders the export fills in, braces added, read from the backend's PLACEHOLDERS. */
const backendPlaceholders = (): string[] => {
  const source = fs.readFileSync(CV_PLACEHOLDERS, 'utf-8')
  const block = /^PLACEHOLDERS: tuple\[str, \.\.\.\] = \(([^)]*)\)/m.exec(source)
  expect(block, `PLACEHOLDERS not found in ${CV_PLACEHOLDERS}`).not.toBeNull()
  return [...block![1].matchAll(/"([a-z][a-z0-9_]*)"/g)].map(m => `{${m[1]}}`)
}

const createTestRouter = (): Router =>
  createRouter({
    history: createWebHistory(),
    routes: [
      { path: '/admin/cv', component: { template: '<div />' } },
      { path: '/admin/login', component: { template: '<div />' } }
    ]
  })

const createWrapper = async (): Promise<VueWrapper> => {
  const router = createTestRouter()
  router.push('/admin/cv')
  await router.isReady()
  const wrapper = mount(AdminCv, {
    global: {
      plugins: [
        createTestingPinia({
          createSpy: vi.fn,
          initialState: { auth: { user: { id: '1', is_admin: true } } }
        }),
        router
      ]
    }
  })
  await flushPromises()
  return wrapper
}

describe('AdminCv', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(api.get).mockImplementation(serveCvData)
    vi.mocked(api.put).mockResolvedValue({ data: profileFixture() })
  })

  it('loads the profile + export and renders the form and preview', async () => {
    const wrapper = await createWrapper()
    expect(api.get).toHaveBeenCalledWith('/api/v1/admin/cv/profile')
    expect(api.get).toHaveBeenCalledWith('/api/v1/admin/cv/export')
    expect((wrapper.find('#cv-name').element as HTMLInputElement).value).toBe('David Dashti')
    expect(wrapper.find('.cv-preview').exists()).toBe(true)
  })

  it('surfaces an error toast and message when loading fails', async () => {
    vi.mocked(api.get).mockRejectedValue(new Error('boom'))
    const wrapper = await createWrapper()
    expect(mockToast.error).toHaveBeenCalledWith('Failed to load CV data')
    expect(wrapper.text()).toContain('Failed to load CV data.')
  })

  it('shows why the export failed and keeps Print and Download disabled', async () => {
    failExport(UNKNOWN_PLACEHOLDER)
    const wrapper = await createWrapper()

    expect(wrapper.find('[role="alert"]').text()).toBe(
      `The CV could not be built: ${UNKNOWN_PLACEHOLDER}`
    )
    expect(buttonNamed(wrapper, 'Print').disabled).toBe(true)
    expect(buttonNamed(wrapper, 'Download JSON').disabled).toBe(true)
    expect(wrapper.find('.cv-preview').exists()).toBe(false)
    // The profile itself loaded, so the form stays up to correct the summary.
    expect((wrapper.find('#cv-summary').element as HTMLTextAreaElement).value).toBe(
      'Security engineer.'
    )
    expect(wrapper.text()).not.toContain('Failed to load CV data.')
    expect(mockToast.error).not.toHaveBeenCalledWith('Failed to load CV data')
  })

  it('says the profile was saved when only the rebuilt CV fails, and disables Print', async () => {
    const wrapper = await createWrapper()
    expect(buttonNamed(wrapper, 'Print').disabled).toBe(false)

    failExport(NO_MERGED_PRS)
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    const message = `The profile was saved, but the CV could not be built: ${NO_MERGED_PRS}`
    expect(api.put).toHaveBeenCalledTimes(1)
    expect(mockToast.error).toHaveBeenCalledWith(message)
    expect(mockToast.error).not.toHaveBeenCalledWith('Failed to save CV profile')
    expect(mockToast.success).not.toHaveBeenCalled()
    expect(wrapper.find('[role="alert"]').text()).toBe(message)
    // The CV built before the save no longer matches the profile: nothing to print.
    expect(buttonNamed(wrapper, 'Print').disabled).toBe(true)
    expect(buttonNamed(wrapper, 'Download JSON').disabled).toBe(true)
    expect(wrapper.find('.cv-preview').exists()).toBe(false)
  })

  it('clears the message and enables Print again once a save builds the CV', async () => {
    failExport(UNKNOWN_PLACEHOLDER)
    const wrapper = await createWrapper()
    expect(wrapper.find('[role="alert"]').exists()).toBe(true)

    vi.mocked(api.get).mockImplementation(serveCvData)
    await wrapper.find('form').trigger('submit')
    await flushPromises()

    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    expect(buttonNamed(wrapper, 'Print').disabled).toBe(false)
    expect(buttonNamed(wrapper, 'Download JSON').disabled).toBe(false)
    expect(wrapper.find('.cv-preview').exists()).toBe(true)
    expect(mockToast.success).toHaveBeenCalledWith('CV profile saved')
  })

  it('lists the placeholders the export fills in under the summary field', async () => {
    const wrapper = await createWrapper()
    const hint = wrapper.find('#cv-summary-hint')

    expect(wrapper.find('#cv-summary').attributes('aria-describedby')).toBe('cv-summary-hint')
    expect(hint.findAll('code').map(c => c.text())).toEqual([
      '{merged_prs}',
      '{merged_projects}',
      '{security_merged_prs}',
      '{security_tools}'
    ])
    expect(hint.findAll('code').map(c => c.text())).toEqual(backendPlaceholders())
    expect(hint.text()).toContain('filled in from the open-source data when the CV is built.')
    expect(hint.text()).toContain('Any other brace stops the build.')
  })

  it('prunes blank language rows before the PUT and toasts success', async () => {
    const wrapper = await createWrapper()
    const addBtn = wrapper.findAll('button').find(b => b.text() === 'Add language')!
    await addBtn.trigger('click') // blank row (left empty)
    await addBtn.trigger('click') // row we will fill
    const langInputs = wrapper.findAll('input[placeholder="Language"]')
    await langInputs[langInputs.length - 1].setValue('French')

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    const body = vi.mocked(api.put).mock.calls[0][1] as { languages: unknown }
    expect(body.languages).toEqual([
      { language: 'Swedish', fluency: 'Native' },
      { language: 'French', fluency: '' }
    ])
    expect(mockToast.success).toHaveBeenCalledWith('CV profile saved')
    // preview re-assembled after save
    expect(api.get).toHaveBeenCalledWith('/api/v1/admin/cv/export')
  })

  it('prunes blank Other rows before the PUT (same 422 trap as languages)', async () => {
    const wrapper = await createWrapper()
    const addBtn = wrapper.findAll('button').find(b => b.text() === 'Add item')!
    await addBtn.trigger('click') // blank row left empty on purpose

    await wrapper.find('form').trigger('submit')
    await flushPromises()

    const body = vi.mocked(api.put).mock.calls[0][1] as { other_items: unknown }
    expect(body.other_items).toEqual(['B-körkort (category B driving licence)'])
  })

  it('surfaces an error toast when saving fails', async () => {
    const wrapper = await createWrapper()
    vi.mocked(api.put).mockRejectedValueOnce(new Error('boom'))
    await wrapper.find('form').trigger('submit')
    await flushPromises()
    expect(mockToast.error).toHaveBeenCalledWith('Failed to save CV profile')
    expect(mockToast.success).not.toHaveBeenCalled()
    // Nothing was stored, so the CV built at load still matches the profile.
    const exportCalls = vi.mocked(api.get).mock.calls.filter(([url]) => url.endsWith('/export'))
    expect(exportCalls).toHaveLength(1)
    expect(buttonNamed(wrapper, 'Print').disabled).toBe(false)
  })

  it('removes a language row', async () => {
    const wrapper = await createWrapper()
    const removeBtn = wrapper.findAll('button').find(b => b.text() === 'Remove')!
    await removeBtn.trigger('click')
    expect(wrapper.findAll('input[placeholder="Language"]').length).toBe(0)
  })

  it('calls window.print from the Print button', async () => {
    // happy-dom has no window.print to spy on — assign a stub.
    const printSpy = vi.fn()
    window.print = printSpy
    const wrapper = await createWrapper()
    const printBtn = wrapper.findAll('button').find(b => b.text().includes('Print'))!
    await printBtn.trigger('click')
    expect(printSpy).toHaveBeenCalled()
  })

  it('downloads the export as JSON with a slugified filename', async () => {
    const createUrl = vi.fn(() => 'blob:x')
    const revokeUrl = vi.fn()
    ;(URL as unknown as { createObjectURL: unknown }).createObjectURL = createUrl
    ;(URL as unknown as { revokeObjectURL: unknown }).revokeObjectURL = revokeUrl
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})

    const wrapper = await createWrapper()
    const dlBtn = wrapper.findAll('button').find(b => b.text() === 'Download JSON')!
    await dlBtn.trigger('click')

    expect(createUrl).toHaveBeenCalled()
    expect(clickSpy).toHaveBeenCalled()
    expect(revokeUrl).toHaveBeenCalledWith('blob:x')
  })
})
