/**
 * Post-build guard for dist invariants that no unit/e2e/visual test can see
 * (CI runs vitest BEFORE the build; playwright asserts rendering, not chunk
 * membership). Chained into build:ssg, so it runs in CI frontend-quality,
 * the lighthouse rebuild, rebake-frontend, and every Vercel deploy.
 *
 * Invariants:
 * 1. marked (the markdown renderer) must never enter the eager homepage
 *    graph. Since the Vite 8 upgrade removed custom chunk grouping
 *    (Rolldown 1.2.1 emits broken module-init code for ANY custom vendor
 *    group — see vite.config.ts), the invariant rests only on module
 *    separation (data/writing.ts is meta-only; data/renderMarkdown.ts is
 *    imported solely by the lazy WritingArticleView route) and Rolldown's
 *    default splitting. Both are silently mutable — this check is the gate.
 * 2. The SW precache must exclude Admin* chunks (single-user bundle; the
 *    admin-table-as-public-surface trap) and MUST include the
 *    ExperienceDetail chunk (experience pages are left to the network, and
 *    an offline in-app navigation to one needs that chunk to render the
 *    retry UI instead of dead-ending in the stale-chunk reload — see the
 *    workbox globIgnores comment).
 * 3. No <style> block or style attribute the CSP does not cover.
 * 4. No excluded repository name and no listed certification or standard
 *    name may appear in the baked pages. This is the only check that sees
 *    CMS/DB CONTENT: the SSG bake inlines the API payload into
 *    __INITIAL_STATE__, so text typed into the admin panel reaches
 *    production without passing a single test.
 * 5. The baked homepage must render project cards: the Projects section once
 *    shipped as a bare heading over an empty client-only widget.
 * 6. Every CSS rule that uses backdrop-filter must ship both the standard and
 *    the -webkit- form: Vite 8's Lightning CSS minifier collapsed the
 *    navbar's pair to the -webkit- form alone, which Chromium and Firefox
 *    ignore.
 * 7. The ingest origin of every Sentry DSN in the bundle must be in the CSP's
 *    connect-src, which names that host exactly. A DSN on another host would
 *    have every error report blocked, and nothing else would say so.
 * 8. No baked page may carry an <iframe>. VideoEmbed and MapEmbed render a
 *    placeholder and create their frame only after a click, so a frame in the
 *    baked HTML would load YouTube or Google Maps as the page loads.
 * 9. Every baked page's head must name that page, once: its own address as
 *    canonical link and og:url (an article's canonical may name the site that
 *    published it first), a title, description, og and twitter texts other
 *    than the homepage's, its JSON-LD blocks, and the charset within the
 *    first 1024 bytes.
 * 10. No baked page may carry a comment from a source file. Template notes in
 *    a page mean that Vue's development build compiled the site.
 */
import fs from 'node:fs'
import path from 'node:path'
import { headProblems, sourceComments } from './bakedMarkup.mjs'
import { bakedTexts } from './bakedText.mjs'
import { BANNED_IN_BAKED_PAGES, findBannedTerms } from './bannedTerms.mjs'
import { EXCLUDED_REPO_DIGESTS, digest, findTerms } from './hashedTerms.mjs'

const dist = path.resolve(import.meta.dirname, '..', 'dist')
const fail = msg => {
  console.error(`[dist-invariants] FAIL: ${msg}`)
  process.exit(1)
}

// A string minification cannot remove: marked's own error-path URL.
const MARKED_MARKER = 'github.com/markedjs/marked'

const indexHtml = fs.readFileSync(path.join(dist, 'index.html'), 'utf-8')
const eagerRefs = [
  ...new Set([...indexHtml.matchAll(/assets\/js\/[A-Za-z0-9._-]+\.js/g)].map(m => m[0]))
]
if (eagerRefs.length === 0) fail('no script refs found in index.html — parser broken?')

for (const ref of eagerRefs) {
  const src = fs.readFileSync(path.join(dist, ref), 'utf-8')
  if (src.includes(MARKED_MARKER)) {
    fail(`marked found in the eager homepage graph (${ref}) — it must stay lazy`)
  }
}

// Self-validation: the marker must still exist SOMEWHERE in the build,
// otherwise this check has gone vacuous (marked renamed its URL, or the
// dependency was dropped) and needs updating.
const allChunks = fs.readdirSync(path.join(dist, 'assets', 'js')).filter(f => f.endsWith('.js'))
const markerLivesIn = allChunks.filter(f =>
  fs.readFileSync(path.join(dist, 'assets', 'js', f), 'utf-8').includes(MARKED_MARKER)
)
if (markerLivesIn.length === 0) {
  fail('marked marker string not found in ANY chunk — the check is vacuous, update MARKED_MARKER')
}

const sw = fs.readFileSync(path.join(dist, 'sw.js'), 'utf-8')
const adminInPrecache = [...sw.matchAll(/assets\/js\/(Admin[A-Za-z]*)-[A-Za-z0-9_-]+\.js/g)].map(
  m => m[1]
)
if (adminInPrecache.length > 0) {
  fail(`Admin chunks leaked into the SW precache: ${[...new Set(adminInPrecache)].join(', ')}`)
}
if (!/ExperienceDetail-[A-Za-z0-9_-]+\.js/.test(sw)) {
  fail('ExperienceDetail chunk missing from the SW precache — offline in-app navigation dead-ends')
}

// 3. CSP: style-src is hash-locked (no 'unsafe-inline' since 2026-09-04), so
//    the BAKED output must ship zero style attributes and no <style> element
//    beyond offline.html's single hashed block. The unit suite guards the
//    SOURCE files; this guards what a build actually emits — vite-ssg, the
//    admin-shell emitter, or any plugin could inject styling the sources
//    never had, and in production that fails silently as unstyled markup.
const walkHtml = dir =>
  fs.readdirSync(dir, { withFileTypes: true }).flatMap(e => {
    const full = path.join(dir, e.name)
    return e.isDirectory() ? walkHtml(full) : e.name.endsWith('.html') ? [full] : []
  })

for (const file of walkHtml(dist)) {
  const html = fs.readFileSync(file, 'utf-8')
  const rel = path.relative(dist, file)
  if (/<[^>]+\sstyle="/i.test(html)) {
    fail(`style attribute in baked ${rel} — style-src has no 'unsafe-inline' to cover it`)
  }
  const styleBlocks = html.match(/<style[\s>]/gi) ?? []
  const allowed = rel === 'offline.html' ? 1 : 0
  if (styleBlocks.length !== allowed) {
    fail(
      `${styleBlocks.length} <style> block(s) in baked ${rel} (allowed: ${allowed}) — ` +
        'each needs its hash in style-src or it will not apply'
    )
  }
}

// ---------------------------------------------------------------------------
// 4. Banned content in the BAKED pages (visible text + __INITIAL_STATE__).
//
// Everything else in CI reads source files. CMS content never appears in a
// source file: it is typed into the admin panel, stored in Postgres, and
// inlined into these pages at build time. So this is the only gate standing
// between the database and production for the two kinds of text below.
//
// A term that current CMS records still contain is added in the same change
// that edits those records, so this gate never blocks a deploy on content that
// no change to this repository can fix.
// ---------------------------------------------------------------------------
// Repository names excluded from the public dashboard: EXCLUDED_REPO_DIGESTS
// in ./hashedTerms.mjs, SHA-256 digests matched against every word run of
// each page. The backend allowlist (services/github_service.py
// PUBLIC_REPO_ALLOWLIST) is the primary control; this is the backstop that
// also covers CMS-authored prose. A failure prints digest prefixes, not text.
//
// Certification and standard names: BANNED_IN_BAKED_PAGES in ./bannedTerms.mjs,
// matched in any case as whole words.

// Both lists are matched against the raw page and against every key and
// string value of its state block and JSON-LD blocks, decoded by
// ./bakedText.mjs; its header says why the raw page alone is not enough.
let decodedStates = 0
let decodedLdJson = 0
for (const file of walkHtml(dist)) {
  const rel = path.relative(dist, file).replace(/\\/g, '/')
  const html = fs.readFileSync(file, 'utf-8')
  let baked
  try {
    baked = bakedTexts(html)
  } catch (error) {
    fail(`baked page ${rel}: ${error.message} — update scripts/bakedText.mjs to match`)
  }
  if (baked.state) decodedStates++
  else if (rel === 'index.html') {
    fail('index.html carries no __INITIAL_STATE__ block — the decoded half of check 4 is vacuous')
  }
  decodedLdJson += baked.ldJson
  const banned = [...new Set(baked.texts.flatMap(text => findBannedTerms(text)))]
  if (banned.length > 0) {
    fail(
      `baked page ${rel} contains ${banned.map(term => `"${term}"`).join(', ')} — this text ` +
        'must not be published. If it came from the CMS, fix the record and rebake; if from ' +
        'source, remove it.'
    )
  }
  const excluded = [
    ...new Set(baked.texts.flatMap(text => findTerms(text, EXCLUDED_REPO_DIGESTS)))
  ].sort()
  if (excluded.length > 0) {
    fail(
      `baked page ${rel} names ${excluded.length} excluded repository name(s), digest ` +
        `${excluded.map(term => digest(term).slice(0, 12)).join(', ')} — this text must ` +
        'not be published. If it came from the CMS, fix the record and rebake; if from ' +
        'source, remove it.'
    )
  }
}

// ---------------------------------------------------------------------------
// 5. The Projects section must ship with actual projects in it.
//
// Without a prerendered grid the section is a bare heading over a client-only,
// IntersectionObserver-gated widget: crawlers, no-JS readers and anyone who
// does not scroll get a section title and nothing else, while the curated
// projects sit in the page's baked JSON state, rendered by no component.
// Nothing fails loudly — the section simply has no content, which is exactly
// the kind of regression that survives review. The bake is a pure function of
// the API response, so an empty grid here means either the fetch degraded or
// the rendering was dropped; both should stop the build.
// ---------------------------------------------------------------------------
const homeCards = (indexHtml.match(/class="[^"]*\bproject-card\b/g) ?? []).length
if (homeCards === 0) {
  fail(
    'baked index.html renders no project cards — the Projects section would ship ' +
      'as a heading over an empty client-only widget. Check that the projects API ' +
      'responded during the bake and that HomeView still renders featuredProjects.'
  )
}

// ---------------------------------------------------------------------------
// 6. backdrop-filter must ship in BOTH forms, in every rule that uses it.
//
// Lightning CSS, Vite 8's minifier under build.cssMinify, treats
// backdrop-filter and -webkit-backdrop-filter as ONE property: a second
// declaration replaces the first, and only an unprefixed one is expanded to
// the prefixes the targets need. NavBar.vue declared the standard form, then
// the -webkit- form, so from the Vite 8 upgrade on the build shipped
// -webkit-backdrop-filter alone. Chromium and Firefox ignore that form, and
// the glass navbar lost its blur everywhere but Safari. The visual suite
// could not see it: its per-pixel colour threshold absorbs a blur that soft.
// Upstream treats declaration order as the author's job
// (parcel-bundler/lightningcss #785, #1327), so the output is what gets
// checked, in both directions:
//   - -webkit- without the standard form: Chromium and Firefox get no blur.
//   - the standard form without -webkit-: Safari before 18 gets none. The CSS
//     targets reach Safari 16.4 (build.target es2022, which Vite maps to its
//     minify targets). If that floor is ever raised past Safari 17, the
//     prefix rightly disappears and this half of the check goes with it.
// ---------------------------------------------------------------------------
const cssDir = path.join(dist, 'assets', 'css')
let backdropRules = 0
let navbarGlass = false
for (const file of fs.readdirSync(cssDir).filter(f => f.endsWith('.css'))) {
  const css = fs.readFileSync(path.join(cssDir, file), 'utf-8')
  // Every declaration block is `prelude{body}` with no brace inside; blocks
  // nested in @media/@layer match on their own, without the wrapper.
  for (const [, prelude, body] of css.matchAll(/([^{}]*)\{([^{}]*)\}/g)) {
    const props = new Set(
      body.split(';').map(decl => {
        const colon = decl.indexOf(':')
        return colon === -1 ? '' : decl.slice(0, colon).trim().toLowerCase()
      })
    )
    const standard = props.has('backdrop-filter')
    const webkit = props.has('-webkit-backdrop-filter')
    if (!standard && !webkit) continue
    backdropRules++
    const where = `${file}: ${prelude.trim().slice(0, 80)}`
    if (!standard) {
      fail(
        `${where} ships -webkit-backdrop-filter without backdrop-filter, so Chromium and ` +
          'Firefox render no blur. Declare only the standard property and let the build ' +
          'add the prefix (see invariant 6).'
      )
    }
    if (!webkit) {
      fail(
        `${where} ships backdrop-filter without -webkit-backdrop-filter, so Safari before 18 ` +
          'renders no blur. Check the CSS targets (see invariant 6).'
      )
    }
    if (/\.navbar-custom(?![\w-])/.test(prelude)) navbarGlass = true
  }
}
if (!navbarGlass) {
  fail(
    'no .navbar-custom rule with backdrop-filter in dist CSS, so invariant 6 has gone ' +
      'vacuous (NavBar.vue renamed the class or dropped the glass): update the check'
  )
}

// ---------------------------------------------------------------------------
// 7. Every Sentry DSN in the bundle must post to an origin connect-src allows.
//
// connect-src names Sentry's ingest host exactly; a regional wildcard would
// also let a script post page data to a stranger's project. CI builds carry
// no DSN, so a DSN moved to another org or region would pass every other gate
// and then have each error report blocked by the CSP. The Vercel build has the
// DSN, so this fails that deploy instead. It prints the origin, never the key.
// ---------------------------------------------------------------------------
const vercel = JSON.parse(
  fs.readFileSync(path.resolve(import.meta.dirname, '..', 'vercel.json'), 'utf-8')
)
const policy = vercel.headers
  .flatMap(rule => rule.headers)
  .find(h => h.key === 'Content-Security-Policy').value
const connectSrc = (policy.match(/(?:^|;\s*)connect-src ([^;]*)/)?.[1] ?? '').trim().split(/\s+/)
const dsnOrigins = new Set()
for (const file of allChunks) {
  const js = fs.readFileSync(path.join(dist, 'assets', 'js', file), 'utf-8')
  for (const [, scheme, host] of js.matchAll(/(https?:\/\/)[0-9A-Za-z]+@([A-Za-z0-9.-]+)\/\d+/g)) {
    dsnOrigins.add(`${scheme}${host}`)
  }
}
if (process.env.VITE_SENTRY_DSN && dsnOrigins.size === 0) {
  fail('VITE_SENTRY_DSN is set but no DSN was found in dist/assets/js: update invariant 7')
}
for (const origin of dsnOrigins) {
  if (!connectSrc.includes(origin)) {
    fail(
      `the bundle's Sentry DSN posts to ${origin}, which vercel.json's connect-src does not ` +
        'allow, so the CSP would block every error report. Put that exact origin in connect-src.'
    )
  }
}

// ---------------------------------------------------------------------------
// 8. No <iframe> in any baked page.
//
// The video and map embeds bake a placeholder; their iframe exists only after
// the placeholder's button is pressed. A frame in the baked HTML would make the
// browser request the embed's host on page load, before any click. The count
// of baked placeholders is reported, not enforced: it depends on which
// experience records carry a video or a map.
// ---------------------------------------------------------------------------
let bakedPlaceholders = 0
for (const file of walkHtml(dist)) {
  const rel = path.relative(dist, file).replace(/\\/g, '/')
  const html = fs.readFileSync(file, 'utf-8')
  if (/<iframe[\s>/]/i.test(html)) {
    fail(
      `<iframe> in baked ${rel}: the embeds must bake their placeholder and create the ` +
        'frame only on a click (VideoEmbed.vue, MapEmbed.vue)'
    )
  }
  bakedPlaceholders += (html.match(/class="[^"]*\bembed-facade\b/g) ?? []).length
}

// ---------------------------------------------------------------------------
// 9. Every baked page's head must name that page, once.
//
// index.html holds the homepage's title, description, og and twitter tags, and
// each view puts its own in their place through useHead while its page is
// baked. If that step fails the page still renders, and no other gate sees it:
// the unit suite mocks useHead everywhere but in bakedHead.spec.ts, and the
// browser tests read the head after hydration, which puts the right tags
// back. Crawlers and link previews read the baked ones. No view takes its
// canonical link or og:url from the API, so both are right even when a call
// fails during the bake and the texts stay general. offline.html is a static
// file with no address of its own.
// ---------------------------------------------------------------------------
let namedHeads = 0
for (const file of walkHtml(dist)) {
  const rel = path.relative(dist, file).replace(/\\/g, '/')
  if (rel === 'offline.html') continue
  const isHome = rel === 'index.html' || rel === 'admin.html'
  const problems = headProblems(fs.readFileSync(file, 'utf-8'), {
    // vercel.json's cleanUrls serves each file without its extension.
    address: `https://dashti.se/${isHome ? '' : rel.replace(/\.html$/, '')}`,
    home: isHome ? undefined : indexHtml,
    // index.html's site-wide graph is on every page; the homepage and the
    // experience pages add a block of their own.
    ldJson: isHome || rel.startsWith('experience/') ? 2 : 1
  })
  if (problems.length > 0) {
    fail(
      `the head of baked ${rel} has ${problems.join(', ')}. Its tags come from index.html and ` +
        "the view's useHead call; vite-ssg and @unhead/vue must share one unhead (npm ls unhead)."
    )
  }
  namedHeads++
}

// ---------------------------------------------------------------------------
// 10. No comment from a source file in any baked page.
//
// Vue's production compiler drops template comments and its development one
// keeps them, in the pages and in the app chunk. Which one Node loads depends
// on NODE_ENV at the moment vite-ssg starts, so build-ssg.mjs sets it first.
// index.html's own notes are dropped by onBeforePageRender in vite.config.ts.
// ---------------------------------------------------------------------------
for (const file of walkHtml(dist)) {
  const rel = path.relative(dist, file).replace(/\\/g, '/')
  const [note] = sourceComments(fs.readFileSync(file, 'utf-8'))
  if (note !== undefined) {
    fail(
      `baked ${rel} carries the source comment "${note.trim().replace(/\s+/g, ' ').slice(0, 80)}". ` +
        "If it is a template's, NODE_ENV was not set before vite-ssg loaded Vue (build-ssg.mjs); " +
        "if it is index.html's, onBeforePageRender in vite.config.ts did not drop it."
    )
  }
}

console.log(
  `[dist-invariants] OK: marked lazy-only (lives in ${markerLivesIn.join(', ')}), ` +
    `${eagerRefs.length} eager chunks clean, Admin excluded + ExperienceDetail present in precache, ` +
    'baked HTML free of unhashed styling, ' +
    `${BANNED_IN_BAKED_PAGES.length} banned terms and ${EXCLUDED_REPO_DIGESTS.size} ` +
    'excluded repository names absent from baked content ' +
    `(${decodedStates} state and ${decodedLdJson} JSON-LD blocks decoded), ` +
    `${homeCards} project cards prerendered, ` +
    `${backdropRules} backdrop-filter rules carry both forms, ` +
    `${dsnOrigins.size} Sentry DSN origin(s) allowed by connect-src, ` +
    `no <iframe> baked (${bakedPlaceholders} media placeholders), ` +
    `${namedHeads} heads give their own address, no source comments baked`
)
