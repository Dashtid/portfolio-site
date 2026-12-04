import { describe, it, expect } from 'vitest'
import { BANNED_IN_BAKED_PAGES, findBannedTerms } from '../../scripts/bannedTerms.mjs'

/**
 * scripts/bannedTerms.mjs lists the certification and standard names that
 * scripts/verify-dist-invariants.mjs fails a baked page on, and matches them in
 * any case as whole words. Synthetic terms show what the matcher finds and what
 * it leaves alone, and the listed names go through the same cases in a loop.
 */

const NAME = 'Example Cert'
const SHORT = 'EXC'

describe('findBannedTerms', () => {
  it.each([
    'Example Cert',
    'Holds the Example Cert.',
    '**EXAMPLE CERT:** since 2020',
    '<strong>example cert</strong>',
    '(Example Cert)',
    'Example Cert-aligned work',
    '{"name":"Example Cert"}'
  ])('finds a listed term in %j', text => {
    expect(findBannedTerms(text, [NAME])).toEqual([NAME])
  })

  it.each(['excellent', 'exceeds', 'TEXC', 'EXCs', 'EXC2', '2EXC'])(
    'does not find a short term inside the longer word %j',
    text => {
      expect(findBannedTerms(text, [SHORT])).toEqual([])
    }
  )

  it('matches a term as literal text, not as a pattern', () => {
    expect(findBannedTerms('version 1x2 (beta)', ['1.2 (beta)'])).toEqual([])
    expect(findBannedTerms('version 1.2 (beta)', ['1.2 (beta)'])).toEqual(['1.2 (beta)'])
  })

  it('returns the terms found in list order', () => {
    expect(findBannedTerms('EXC, then Example Cert', [NAME, SHORT])).toEqual([NAME, SHORT])
  })
})

describe('BANNED_IN_BAKED_PAGES', () => {
  it('finds every listed name alone, in markup and in any case', () => {
    for (const term of BANNED_IN_BAKED_PAGES) {
      const texts = [term, `<strong>${term.toUpperCase()}:</strong>`, `(${term.toLowerCase()})`]
      for (const text of texts) {
        expect(findBannedTerms(text), text).toContain(term)
      }
    }
  })

  it('finds no listed name glued to a longer word', () => {
    for (const term of BANNED_IN_BAKED_PAGES) {
      expect(findBannedTerms(`x${term}`), term).not.toContain(term)
      expect(findBannedTerms(`${term}9`), term).not.toContain(term)
    }
  })

  it('finds nothing in prose that names other standards', () => {
    const prose = 'Security mechanisms under IEC 81001-5-1, IEC 62304, ISO 13485 and NIS 2.'
    expect(findBannedTerms(prose)).toEqual([])
  })
})
