/**
 * What invariants 9 and 10 in verify-dist-invariants.mjs read from the markup
 * of one baked page: the head tags that say which page it is, and the
 * comments that came from a source file.
 */

/** The head tags that say which page this is. Each belongs in the head once. */
const IDENTITY = [
  'title',
  'description',
  'canonical',
  'og:title',
  'og:description',
  'og:url',
  'twitter:title',
  'twitter:description'
]

/** A title, meta or link tag: its name, its attributes and the text after it. */
const HEAD_TAG = /<(title|meta|link)\b((?:"[^"]*"|[^>"])*)>([^<]*)/gi

const CHARSET_TAG = /<meta charset="[^"]+">/i

/** Every value each identity tag has in the page's head, in page order. */
const identityOf = html => {
  const values = new Map(IDENTITY.map(name => [name, []]))
  const head = html.slice(0, html.indexOf('</head>'))
  for (const [, tag, attributes, text] of head.matchAll(HEAD_TAG)) {
    const attribute = name => new RegExp(`\\s${name}="([^"]*)"`, 'i').exec(attributes)?.[1] ?? ''
    if (tag === 'title') values.get('title').push(text)
    else if (tag === 'link') values.get(attribute('rel'))?.push(attribute('href'))
    else values.get(attribute('name') || attribute('property'))?.push(attribute('content'))
  }
  return values
}

/**
 * Whether the page at `address` may carry `value` as its og:url or canonical.
 * Both give the page's own address. Only the canonical of an article may name
 * another https site: the one that published it first.
 */
const fitsAddress = (name, value, address) => {
  const url = URL.parse(value)
  const own = new URL(address)
  if (url?.href === own.href) return true
  const article = own.pathname.startsWith('/writing/')
  return name === 'canonical' && article && url?.protocol === 'https:' && url.host !== own.host
}

/**
 * What is wrong with the head of the baked page served at `address`: an
 * identity tag that is missing, repeated or empty; an address other than the
 * page's own; a text that is the homepage's (index.html's static tags show
 * through where a page's own are lost); a number of JSON-LD blocks other than
 * `ldJson`; a charset declaration that does not end within the first 1024
 * bytes. `home` is the homepage's HTML, left out for the homepage itself and
 * for admin.html, its copy.
 */
export const headProblems = (html, { address, home, ldJson = 1 }) => {
  const problems = []
  const homepage = home === undefined ? undefined : identityOf(home)
  for (const [name, values] of identityOf(html)) {
    if (values.length === 0) problems.push(`no ${name}`)
    else if (values.length > 1) problems.push(`${values.length} ${name} tags`)
    else if (values[0].trim() === '') problems.push(`an empty ${name}`)
    else if (name === 'canonical' || name === 'og:url') {
      if (!fitsAddress(name, values[0], address)) {
        problems.push(`${name} ${values[0]} instead of ${address}`)
      }
    } else if (homepage?.get(name).includes(values[0])) problems.push(`the homepage's ${name}`)
  }
  const blocks = html.split('<script type="application/ld+json">').length - 1
  if (blocks !== ldJson) problems.push(`${blocks} JSON-LD blocks instead of ${ldJson}`)
  const charset = CHARSET_TAG.exec(html)
  if (!charset || Buffer.byteLength(html.slice(0, charset.index) + charset[0]) > 1024) {
    problems.push('no charset within the first 1024 bytes')
  }
  return problems
}

/** The comments Vue writes and hydrates by: fragment ends, v-if gaps, teleports. */
const VUE_COMMENT = /^(?:\[|\]|teleport .*)?$/

/** The text of every comment in the page that Vue did not write. */
export const sourceComments = html =>
  html
    .split('<!--')
    .slice(1)
    .map(part => part.split('-->')[0])
    .filter(text => !VUE_COMMENT.test(text))
