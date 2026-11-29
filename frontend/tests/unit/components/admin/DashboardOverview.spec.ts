import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'
import DashboardOverview from '@/components/admin/DashboardOverview.vue'
import apiClient from '@/api/client'
import { adminLogger } from '@/utils/logger'

// The component reads GET /api/v1/admin/sentry-panel on mount. The client is
// mocked so no request leaves the test, and each case sets the response.
vi.mock('@/api/client', () => ({
  default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() }
}))

// The endpoint's response when SENTRY_ISSUES_URL is unset and the backend
// has no SENTRY_DSN or has ERROR_TRACKING_ENABLED false. SENTRY_DSN and
// SENTRY_ISSUES_URL are unset by default, so a default backend returns this.
const PANEL_DISABLED = { enabled: false, issues_url: null }
const ISSUES_URL = 'https://example.sentry.io/issues/'

// Minimal router so the <router-link>s in the action buttons resolve.
const makeRouter = () =>
  createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/admin/companies', component: { template: '<div />' } },
      { path: '/admin/projects', component: { template: '<div />' } },
      { path: '/admin/analytics', component: { template: '<div />' } }
    ]
  })

const baseProps = {
  companiesCount: 2,
  skillsCount: 3,
  projectsCount: 4,
  featuredCount: 1,
  loadError: null
}

// Mounts and waits for the mount request to settle.
const mountSettled = async () => {
  const wrapper = mount(DashboardOverview, {
    props: baseProps,
    global: { plugins: [makeRouter()] }
  })
  await flushPromises()
  return wrapper
}

describe('DashboardOverview', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(apiClient.get).mockResolvedValue({ data: PANEL_DISABLED })
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('renders a stat card per metric with the expected counts', () => {
    const wrapper = mount(DashboardOverview, {
      props: baseProps,
      global: { plugins: [makeRouter()] }
    })

    const values = wrapper.findAll('.stat-value').map(el => el.text())
    expect(values).toEqual(['2', '3', '4', '1'])

    const labels = wrapper.findAll('.stat-label').map(el => el.text())
    expect(labels).toEqual(['Companies', 'Skills', 'Projects', 'Featured'])
  })

  it('renders all four quick-action buttons in order', () => {
    const wrapper = mount(DashboardOverview, {
      props: baseProps,
      global: { plugins: [makeRouter()] }
    })

    const labels = wrapper.findAll('.action-button').map(el => el.text())
    expect(labels).toEqual(['Add Experience', 'New Project', 'View Analytics', 'View Site'])
  })

  it('opens the View Site link in a new tab', () => {
    const wrapper = mount(DashboardOverview, {
      props: baseProps,
      global: { plugins: [makeRouter()] }
    })
    const viewSite = wrapper.find('a.action-button[href="/"]')
    expect(viewSite.exists()).toBe(true)
    expect(viewSite.attributes('target')).toBe('_blank')
  })

  it('hides the error alert when loadError is null', () => {
    const wrapper = mount(DashboardOverview, {
      props: baseProps,
      global: { plugins: [makeRouter()] }
    })
    expect(wrapper.find('.error-alert').exists()).toBe(false)
  })

  it('shows the error alert + retry button when loadError is set', () => {
    const wrapper = mount(DashboardOverview, {
      props: { ...baseProps, loadError: 'Backend down' },
      global: { plugins: [makeRouter()] }
    })
    const alert = wrapper.find('.error-alert')
    expect(alert.exists()).toBe(true)
    expect(alert.attributes('role')).toBe('alert')
    expect(alert.text()).toContain('Backend down')
    expect(wrapper.find('.retry-button').exists()).toBe(true)
  })

  it('emits retry when the retry button is clicked', async () => {
    const wrapper = mount(DashboardOverview, {
      props: { ...baseProps, loadError: 'oops' },
      global: { plugins: [makeRouter()] }
    })
    await wrapper.find('.retry-button').trigger('click')
    expect(wrapper.emitted('retry')).toHaveLength(1)
  })

  it('handles zero counts (empty state)', () => {
    const wrapper = mount(DashboardOverview, {
      props: {
        companiesCount: 0,
        skillsCount: 0,
        projectsCount: 0,
        featuredCount: 0,
        loadError: null
      },
      global: { plugins: [makeRouter()] }
    })
    const values = wrapper.findAll('.stat-value').map(el => el.text())
    expect(values).toEqual(['0', '0', '0', '0'])
  })

  describe('Sentry panel', () => {
    it('requests the panel config once on mount', async () => {
      await mountSettled()

      expect(apiClient.get).toHaveBeenCalledTimes(1)
      expect(apiClient.get).toHaveBeenCalledWith('/api/v1/admin/sentry-panel')
    })

    it('stays hidden when the endpoint reports enabled: false', async () => {
      const wrapper = await mountSettled()

      expect(wrapper.find('[data-testid="sentry-panel"]').exists()).toBe(false)
    })

    it('shows the panel and an Open Sentry link when an issues URL is set', async () => {
      vi.mocked(apiClient.get).mockResolvedValueOnce({
        data: { enabled: true, issues_url: ISSUES_URL }
      })
      const wrapper = await mountSettled()

      const panel = wrapper.find('[data-testid="sentry-panel"]')
      expect(panel.exists()).toBe(true)
      expect(panel.find('.sentry-panel-subtitle').text()).toBe(
        'Sentry is wired up. Open the issues view for the last 24h.'
      )
      const link = panel.find('a.sentry-cta')
      expect(link.attributes('href')).toBe(ISSUES_URL)
      expect(link.attributes('target')).toBe('_blank')
      expect(link.attributes('rel')).toBe('noopener noreferrer')
    })

    it('shows the panel without a link when issues_url is null', async () => {
      vi.mocked(apiClient.get).mockResolvedValueOnce({
        data: { enabled: true, issues_url: null }
      })
      const wrapper = await mountSettled()

      const panel = wrapper.find('[data-testid="sentry-panel"]')
      expect(panel.exists()).toBe(true)
      expect(panel.find('.sentry-panel-subtitle').text()).toBe(
        'Sentry is wired up but no issues URL is configured.'
      )
      expect(panel.find('a.sentry-cta').exists()).toBe(false)
    })

    it('stays hidden and logs the error when the request fails', async () => {
      const failure = new Error('Network Error')
      vi.mocked(apiClient.get).mockRejectedValueOnce(failure)
      const logged = vi.spyOn(adminLogger, 'error').mockImplementation(() => {})
      const wrapper = await mountSettled()

      expect(wrapper.find('[data-testid="sentry-panel"]').exists()).toBe(false)
      expect(logged).toHaveBeenCalledWith('Failed to load Sentry panel config:', failure)
      expect(wrapper.findAll('.stat-value').map(el => el.text())).toEqual(['2', '3', '4', '1'])
    })
  })
})
