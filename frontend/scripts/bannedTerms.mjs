/**
 * The certification and standard names that no baked page may carry, and the
 * matcher verify-dist-invariants.mjs runs over each page's texts.
 *
 * A term matches in any case, as written, and only as whole words: a letter or
 * digit right before or after it puts it inside a longer word, which is no
 * match. Words are runs of a-z and 0-9, as in ./hashedTerms.mjs.
 */

/** Names that no baked page may carry. */
export const BANNED_IN_BAKED_PAGES = [
  'AZ-500',
  'Certified Ethical Hacker',
  'ISO 27001 Lead Implementer',
  'ISO 27001',
  'ISO/IEC 27001',
  'IS' + 'MS'
]

const SPECIAL = /[.*+?^${}()|[\]\\]/g
const patterns = new Map()

/** `term` as a pattern that finds it in any case and only as whole words. */
const wholeWords = term => {
  if (!patterns.has(term)) {
    const literal = term.replace(SPECIAL, '\\$&')
    patterns.set(term, new RegExp(`(?<![a-z0-9])${literal}(?![a-z0-9])`, 'i'))
  }
  return patterns.get(term)
}

/** The terms in `terms` (by default the names above) that `text` carries, in list order. */
export const findBannedTerms = (text, terms = BANNED_IN_BAKED_PAGES) =>
  terms.filter(term => wholeWords(term).test(text))
