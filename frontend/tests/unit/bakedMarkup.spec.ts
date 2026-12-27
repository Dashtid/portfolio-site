import { describe, it, expect } from 'vitest'
import { headProblems, sourceComments } from '../../scripts/bakedMarkup.mjs'

/**
 * scripts/bakedMarkup.mjs judges a baked page's head and its comments for
 * invariants 9 and 10 in scripts/verify-dist-invariants.mjs. `page` writes a
 * head the way vite-ssg does: one tag a line, values in double quotes.
 */

const SITE_GRAPH = '<script type="application/ld+json">{"@type":"Person"}</script>'

const page = (name: string): string => `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<title>${name} | David Dashti</title>
<meta property="og:title" content="${name}">
<meta property="og:description" content="What ${name} holds">
<meta property="og:url" content="https://dashti.se/${name}">
<meta property="og:image" content="https://dashti.se/images/share-card.png">
<meta name="twitter:title" content="${name}">
<meta name="twitter:description" content="What ${name} holds">
${SITE_GRAPH}
<meta name="description" content="What ${name} holds">
<link rel="canonical" href="https://dashti.se/${name}">
</head><body><div id="app"><svg><title>Logo</title></svg></div></body></html>`

const home = page('home')
const address = 'https://dashti.se/privacy'
const article = 'https://dashti.se/writing/first'
const elsewhere = 'https://example.com/first'

/** The page at `at` with `value` as its canonical or its og:url. */
const carrying = (at: string, name: string, value: string): string => {
  const tag = name === 'canonical' ? 'rel="canonical" href="' : 'property="og:url" content="'
  return page(at.replace('https://dashti.se/', '')).replace(`${tag}${at}"`, `${tag}${value}"`)
}

describe('headProblems', () => {
  it('accepts a page that names itself once, and ignores titles outside the head', () => {
    expect(headProblems(page('privacy'), { address, home })).toEqual([])
  })

  it('reads a value that holds a > as a whole', () => {
    const html = page('privacy').replace('content="What privacy holds">', 'content=" > what">')
    expect(headProblems(html, { address, home })).toEqual([])
  })

  it('accepts a canonical on another site, where an article was first published', () => {
    const html = carrying(article, 'canonical', elsewhere)
    expect(headProblems(html, { address: article, home })).toEqual([])
  })

  it('accepts an address with a letter that a browser encodes', () => {
    const html = page('writing/s\u00e4kerhet')
    const at = 'https://dashti.se/writing/s\u00e4kerhet'
    expect(headProblems(html, { address: at, home })).toEqual([])
  })

  it('reports the head of another page', () => {
    expect(headProblems(page('colophon'), { address, home })).toEqual([
      `canonical https://dashti.se/colophon instead of ${address}`,
      `og:url https://dashti.se/colophon instead of ${address}`
    ])
  })

  it.each([
    [address, 'canonical', '/privacy'],
    [address, 'og:url', '/privacy'],
    [address, 'canonical', elsewhere],
    [article, 'og:url', elsewhere],
    [article, 'canonical', 'https://dashti.se/writing/second'],
    [article, 'canonical', 'http://example.com/first']
  ])('reports %s with the %s %s', (at, name, value) => {
    expect(headProblems(carrying(at, name, value), { address: at, home })).toEqual([
      `${name} ${value} instead of ${at}`
    ])
  })

  it.each([
    ['no title', '<title>privacy | David Dashti</title>', ''],
    ['an empty title', 'privacy | David Dashti', ' '],
    ['no canonical', '<link rel="canonical" href="https://dashti.se/privacy">', ''],
    [
      'an empty og:description',
      'og:description" content="What privacy holds"',
      'og:description" content=""'
    ],
    ['2 og:url tags', '</head>', '<meta property="og:url" content="https://dashti.se"></head>'],
    ['2 title tags', '</head>', '<title>Second</title></head>'],
    ['0 JSON-LD blocks instead of 1', SITE_GRAPH, ''],
    ['2 JSON-LD blocks instead of 1', SITE_GRAPH, SITE_GRAPH + SITE_GRAPH],
    ['no charset within the first 1024 bytes', '<meta charset="utf-8">', '']
  ])('reports %s', (problem, from, to) => {
    expect(headProblems(page('privacy').replace(from, to), { address, home })).toEqual([problem])
  })

  it('reports every tag that still holds the value of the homepage', () => {
    expect(headProblems(home, { address, home })).toEqual([
      "the homepage's title",
      "the homepage's description",
      `canonical https://dashti.se/home instead of ${address}`,
      "the homepage's og:title",
      "the homepage's og:description",
      `og:url https://dashti.se/home instead of ${address}`,
      "the homepage's twitter:title",
      "the homepage's twitter:description"
    ])
    expect(headProblems(home, { address: 'https://dashti.se/home' })).toEqual([])
  })

  it('reads the address of the homepage with and without its slash', () => {
    const html = page('home')
      .replace('href="https://dashti.se/home"', 'href="https://dashti.se/"')
      .replace('content="https://dashti.se/home"', 'content="https://dashti.se"')
    expect(headProblems(html, { address: 'https://dashti.se/' })).toEqual([])
  })

  it('counts bytes, not characters, up to the end of the charset tag', () => {
    const before = Buffer.byteLength('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">')
    const padded = (bytes: number): string =>
      page('privacy').replace('<head>', `<head>${'\u00e9'.repeat((bytes - before) / 2)}`)
    // `before` is odd, so the last byte that fits is 1023.
    expect(headProblems(padded(1023), { address, home })).toEqual([])
    expect(headProblems(padded(1025), { address, home })).toEqual([
      'no charset within the first 1024 bytes'
    ])
  })
})

describe('sourceComments', () => {
  it('leaves out the comments Vue hydrates by', () => {
    const html =
      '<div><!--[--><p>One</p><!--]--><!----><!--teleport start--><!--teleport end--></div>'
    expect(sourceComments(html)).toEqual([])
  })

  it('returns the text of every other comment, line breaks included', () => {
    const html =
      '<!-- a note --><div><!--[--><!-- eslint-disable\n  vue/no-v-html --><!--]--></div>'
    expect(sourceComments(html)).toEqual([' a note ', ' eslint-disable\n  vue/no-v-html '])
  })
})
