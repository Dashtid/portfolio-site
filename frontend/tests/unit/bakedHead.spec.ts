import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createTestingPinia } from '@pinia/testing'
import { createHead as createClientHead, renderDOMHead } from '@unhead/vue/client'
import { createHead as createServerHead, transformHtmlTemplate } from '@unhead/vue/server'
import { createMemoryHistory, createRouter } from 'vue-router'
import apiClient from '@/api/client'
import ExperienceDetail from '@/views/experience/ExperienceDetail.vue'
import WritingArticleView from '@/views/writing/WritingArticleView.vue'
import { headProblems } from '../../scripts/bakedMarkup.mjs'

// tests/setup.ts replaces useHead for every other spec. This one bakes a view's
// head into index.html with the same unhead call vite-ssg makes, and reads the
// result as a crawler or a browser with scripts off does.
vi.unmock('@unhead/vue')
vi.mock('@/api/client', () => ({ default: { get: vi.fn() } }))
vi.mock('@/services/analytics', () => ({ default: { trackPageView: vi.fn() } }))
vi.mock('@/components/NavBar.vue', () => ({ default: { template: '<nav />' } }))
vi.mock('@/components/FooterSection.vue', () => ({ default: { template: '<footer />' } }))
vi.mock('@/data/renderMarkdown', () => ({ renderMarkdown: (body: string): string => body }))

const NAME = 'Reader & <iframe> &copy; "Co"'
const TEXT = "Moved a <style> block, </head> and <!-- a note --> out of R&D's &lt;pages&gt;."

vi.mock('@/data/writing', () => ({
  findPost: () => ({ title: NAME, description: TEXT, date: '2026-01-02', canonical: null }),
  findPostBody: () => ''
}))

// index.html without its notes, which onBeforePageRender in vite.config.ts drops.
const template = readFileSync(resolve(__dirname, '../../index.html'), 'utf-8')
  .split('<!--')
  .map((part, i) => (i === 0 ? part : part.slice(part.indexOf('-->') + '-->'.length)))
  .join('')

const open = async (view: unknown, path: string, head: unknown): Promise<void> => {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/experience/:id', component: { template: '<div />' } },
      { path: '/writing/:slug', component: { template: '<div />' } },
      { path: '/:rest(.*)*', component: { template: '<div />' } }
    ]
  })
  await router.push(path)
  const pinia = createTestingPinia({ createSpy: vi.fn, stubActions: false })
  mount(view as never, { global: { plugins: [router, pinia, head as never] } })
  await flushPromises()
}

const bake = async (view: unknown, path: string): Promise<string> => {
  vi.stubEnv('SSR', true)
  const head = createServerHead()
  await open(view, path, head)
  return transformHtmlTemplate(head, template)
}

const parse = (html: string): Document => new DOMParser().parseFromString(html, 'text/html')

/** The content of each named meta tag. */
const contents = (page: Document, names: string[]): Array<string | null | undefined> =>
  names.map(name =>
    page.head
      .querySelector(`meta[name="${name}"], meta[property="${name}"]`)
      ?.getAttribute('content')
  )

const TEXTS = ['description', 'og:description', 'twitter:description']

/** The page's title and the two a link preview shows. */
const titles = (page: Document): Array<string | null | undefined> => [
  page.title,
  ...contents(page, ['og:title', 'twitter:title'])
]

const PAGES = [
  ['an experience page', ExperienceDetail, '/experience/co-1', 2],
  ['an article page', WritingArticleView, '/writing/first', 1]
] as const

describe('text from the API or an article in the head', () => {
  beforeEach(() => {
    // Every case in the browser writes to this one document.
    document.head.replaceChildren()
    vi.mocked(apiClient.get).mockResolvedValue({
      data: {
        id: 'co-1',
        name: NAME,
        title: 'Engineer',
        description: TEXT,
        start_date: '2020-01-01'
      }
    })
  })
  afterEach(() => vi.unstubAllEnvs())

  it.each(PAGES)('reads as typed on %s when baked', async (_, view, path, ldJson) => {
    const html = await bake(view, path)
    const page = parse(html)

    expect(contents(page, TEXTS)).toEqual([TEXT, TEXT, TEXT])
    for (const title of titles(page)) expect(title).toContain(NAME)
    // What the dist invariants read is the markup itself.
    expect(html).not.toMatch(/<iframe|<style|<!--/)
    const address = `https://dashti.se${path}`
    expect(headProblems(html, { address, home: template, ldJson })).toEqual([])
  })

  it.each(PAGES)('reads as typed on %s in the browser', async (_, view, path) => {
    const head = createClientHead()
    await open(view, path, head)
    renderDOMHead(head)

    expect(contents(document, TEXTS)).toEqual([TEXT, TEXT, TEXT])
    for (const title of titles(document)) expect(title).toContain(NAME)
  })
})
