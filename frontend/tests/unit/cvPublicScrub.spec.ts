import { describe, it, expect } from 'vitest'
import { execFileSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import {
  EXCLUDED_REPO_DIGESTS,
  OTHER_REPO_DIGESTS,
  digest,
  findTerms
} from '../../scripts/hashedTerms.mjs'

/**
 * cv/ sits in a PUBLIC repo but is fed from PII-carrying local files
 * (cv/source/, cv/exports/ — phone, personal email, photo). The split is
 * deliberate: those two directories are git-ignored and have never been
 * committed, while resume.json is the scrubbed public JSON Resume record.
 *
 * A correct .gitignore and a clean working copy are different claims from
 * a clean COMMITTED tree, so these tests scan what git actually tracks, not
 * what the ignore file promises.
 * ci-cd.yml's `changes` filter includes cv/** for the same reason: a
 * commit touching only cv/ must still run this suite.
 */

const REPO_ROOT = path.resolve(__dirname, '../../..')
const CV_DIR = path.join(REPO_ROOT, 'cv')

// The complete allowed public surface of cv/. Adding ANY new tracked file
// under cv/ must be a deliberate act that updates this list.
const ALLOWED_TRACKED = ['cv/.gitignore', 'cv/README.md', 'cv/resume.json']

const trackedUnderCv = (): string[] =>
  execFileSync('git', ['ls-files', 'cv/'], { cwd: REPO_ROOT, encoding: 'utf-8' })
    .split('\n')
    .map(l => l.trim())
    .filter(Boolean)

// Collect every string value in a JSON tree, with its object path for
// readable failure output.
const stringValues = (node: unknown, at = '$'): Array<{ at: string; value: string }> => {
  if (typeof node === 'string') return [{ at, value: node }]
  if (Array.isArray(node)) return node.flatMap((v, i) => stringValues(v, `${at}[${i}]`))
  if (node && typeof node === 'object') {
    return Object.entries(node).flatMap(([k, v]) => stringValues(v, `${at}.${k}`))
  }
  return []
}

describe('cv/ public-repo scrub guard', () => {
  it('tracks exactly the three scrubbed files — source/ and exports/ stay out of git', () => {
    expect(trackedUnderCv().sort()).toEqual([...ALLOWED_TRACKED].sort())
  })

  it('resume.json keeps contact channels empty (site is the CV; contact is LinkedIn-only)', () => {
    const resume = JSON.parse(fs.readFileSync(path.join(CV_DIR, 'resume.json'), 'utf-8'))
    expect(resume.basics.email).toBe('')
    expect(resume.basics.phone).toBe('')
  })

  it('no string in resume.json smells like an email, phone number or personnummer', () => {
    const resume = JSON.parse(fs.readFileSync(path.join(CV_DIR, 'resume.json'), 'utf-8'))
    const pii = [
      /\S+@\S+\.\S+/, // email
      /\+\d[\d\s-]{7,}/, // international phone
      /\b\d{6}[-+]\d{4}\b/ // personnummer
    ]
    const hits = stringValues(resume).filter(({ value }) => pii.some(re => re.test(value)))
    expect(hits, JSON.stringify(hits, null, 2)).toEqual([])
  })

  it("cv/.gitignore still declares the PII directories, so the tripwire's belt keeps its braces", () => {
    const ignore = fs.readFileSync(path.join(CV_DIR, '.gitignore'), 'utf-8')
    expect(ignore).toMatch(/^source\/$/m)
    expect(ignore).toMatch(/^exports\/$/m)
  })
})

/**
 * Tree-wide banned-term guard.
 *
 * The suite above scans cv/ for PII only. A scrubber that inspects one
 * directory and a clean COMMITTED tree are different claims, so this guard
 * scans every tracked text file instead.
 *
 * Three rules, and the second is deliberately a different shape:
 *
 * 1. The TECHNIQUE token is zero-match anywhere in the tree.
 * 2. The PROTOCOL token may not share a line with any of the WEAKNESS_TERMS.
 *    That one is an ADJACENCY gate, not zero-match: the protocol name itself
 *    appears in the skills lists of resume.json and seed_data.py, and the
 *    last test below pins that it stays in resume.json.
 * 3. The repository names listed in scripts/hashedTerms.mjs
 *    (EXCLUDED_REPO_DIGESTS and OTHER_REPO_DIGESTS) are zero-match anywhere in
 *    the tree too. They are matched by SHA-256 digest, so a failure prints the
 *    file, the line and a digest prefix.
 *
 * Tokens are assembled from fragments so this guard never matches itself.
 */
const PROTOCOL = 'DI' + 'COM'
const TECHNIQUE = 'fu' + 'zz'

// A line naming the protocol AND any of these fails the guard.
const WEAKNESS_TERMS = [TECHNIQUE, 'vulnerab', 'exploit', 'attack surface', 'pentest']

const SKIP_EXT = new Set([
  '.png',
  '.jpg',
  '.jpeg',
  '.gif',
  '.webp',
  '.avif',
  '.ico',
  '.svg',
  '.pdf',
  '.woff',
  '.woff2',
  '.ttf',
  '.eot',
  '.zip',
  '.gz',
  '.lock'
])

const trackedTextFiles = (): string[] =>
  execFileSync('git', ['ls-files'], {
    cwd: REPO_ROOT,
    encoding: 'utf-8',
    maxBuffer: 32 * 1024 * 1024
  })
    .split('\n')
    .map(l => l.trim())
    .filter(Boolean)
    .filter(f => !SKIP_EXT.has(path.extname(f).toLowerCase()))

/** Every tracked text file and its content. */
const trackedTexts = (): Array<{ file: string; raw: string }> => {
  const out: Array<{ file: string; raw: string }> = []
  for (const file of trackedTextFiles()) {
    const abs = path.join(REPO_ROOT, file)
    let raw: string
    try {
      raw = fs.readFileSync(abs, 'utf-8')
    } catch {
      continue // unreadable or deleted-but-tracked; not this guard's business
    }
    if (raw.includes('\u0000')) continue // binary
    out.push({ file, raw })
  }
  return out
}

/** Every line of every tracked text file. */
const scanLines = (): Array<{ file: string; line: number; text: string }> =>
  trackedTexts().flatMap(({ file, raw }) =>
    raw.split('\n').map((text, i) => ({ file, line: i + 1, text }))
  )

describe('tracked-tree banned-term guard', () => {
  it('names the dynamic-testing technique nowhere in the tracked tree', () => {
    const hits = scanLines()
      .filter(({ text }) => text.toLowerCase().includes(TECHNIQUE))
      .map(({ file, line, text }) => `${file}:${line}: ${text.trim().slice(0, 160)}`)
    expect(hits, `Technique name found in tracked files:\n${hits.join('\n')}`).toEqual([])
  })

  it('never puts the imaging protocol on the same line as a weakness class', () => {
    const hits = scanLines()
      .filter(({ text }) => {
        const lower = text.toLowerCase()
        if (!lower.includes(PROTOCOL.toLowerCase())) return false
        return WEAKNESS_TERMS.some(term => lower.includes(term))
      })
      .map(({ file, line, text }) => `${file}:${line}: ${text.trim().slice(0, 160)}`)
    expect(hits, `Protocol on the same line as a weakness term:\n${hits.join('\n')}`).toEqual([])
  })

  it('names no listed repository anywhere in the tracked tree', () => {
    const digests = new Set([...EXCLUDED_REPO_DIGESTS, ...OTHER_REPO_DIGESTS])
    const hits = trackedTexts().flatMap(({ file, raw }) =>
      findTerms(raw, digests).map(term => {
        const line = raw.split('\n').findIndex(text => findTerms(text, digests).includes(term))
        return `${file}:${line + 1 || '?'}: digest ${digest(term).slice(0, 12)}`
      })
    )
    expect(hits, `Listed repository names found in tracked files:\n${hits.join('\n')}`).toEqual([])
  }, 60_000)

  it('keeps the bare protocol name, which is a load-bearing medtech keyword', () => {
    // Asserts the gate is adjacency and not zero-match. If this ever fails,
    // someone "fixed" the guard above by deleting a keyword worth keeping.
    const resume = JSON.parse(fs.readFileSync(path.join(CV_DIR, 'resume.json'), 'utf-8'))
    const keywords = (resume.skills as Array<{ keywords?: string[] }>).flatMap(
      s => s.keywords ?? []
    )
    expect(keywords).toContain(PROTOCOL)
  })
})

/**
 * Tracking ids in frontend/.
 *
 * Comments, docs and build scripts under frontend/ say what the code does,
 * and an id that a reader cannot look up tells them nothing. The shapes in
 * TRACKING_IDS are zero-match in every tracked text file under frontend/
 * but LOCK_FILE, except on the lines pinned below: test titles that still
 * carry one, and the comment inside offline.html's inline script, whose
 * SHA-256 vercel.json pins (editing it changes the CSP header too). A pin
 * is a line count per file, so a new id fails at once, and a title renamed
 * without its id fails until its pin is lowered.
 *
 * The last three shapes are the planning labels of the backend's rule in
 * backend/tests/test_docstring_provenance.py. Each pattern is written so
 * that this file never matches it.
 */
const TRACKING_IDS = [
  /\bD\d+-[A-Z][A-Z0-9]*(?:-\d+)?\b/,
  /\b(?:PERF|DB|BUGS|SEC|BE|FE|A11Y|UX|CI|OPS|INF|DSN|CNT|FEAT|SEO|L|M)-\d{1,3}[A-Z]?\b/,
  /\b(?:TESTS?|ADMIN|OBS|INFRA|DASH|HERO|CONTENT)-\d{1,3}\b/,
  /\b[Ss]print[ -]?\d+\b/,
  /\b[Ss]prints?\b|\bPhase\s+\d+\b|\b(?:campaign|round)\s+D\d\b/,
  /(?<!AWS\s)(?<!Amazon\s)\bS\d\b(?![\s-]+(?:buckets?|compatible|API|object|storage)\b)/,
  /\b\d{4}-\d{2}(?:-\d{2})?\s+(?:[\w-]+\s+)?[Rr]eview\b/
]

// npm writes this file, and its base64 integrity hashes can hold a capital
// S and one digit between two separators by chance.
const LOCK_FILE = 'frontend/package-lock.json'

// Spec files whose test titles still carry a tracking id, and how many do.
const TITLE_PINS: Record<string, number> = {
  'frontend/tests/unit/api/client.spec.ts': 1,
  'frontend/tests/unit/components/MapEmbed.spec.ts': 2,
  'frontend/tests/unit/components/VideoEmbed.spec.ts': 1,
  'frontend/tests/unit/cspHashes.spec.ts': 1,
  'frontend/tests/unit/data/renderMarkdown.spec.ts': 1,
  'frontend/tests/unit/data/writing.spec.ts': 2,
  'frontend/tests/unit/views/HomeView.spec.ts': 2,
  'frontend/tests/unit/views/WritingViews.spec.ts': 1,
  'frontend/tests/unit/views/experience/ExperienceDetail.spec.ts': 5
}

// Other files with a pinned line: offline.html's CSP-hashed inline script.
const OTHER_PINS: Record<string, number> = { 'frontend/public/offline.html': 1 }

const TITLE_LINE = /^\s*(?:describe|it|test)(?:\.\w+)*\(\s*['"`]/

describe('frontend tracking-id guard', () => {
  it('finds tracking ids under frontend/ only on the pinned lines', () => {
    const pinned: Record<string, number> = {}
    const stray: string[] = []
    for (const { file, raw } of trackedTexts()) {
      if (!file.startsWith('frontend/') || file === LOCK_FILE) continue
      raw.split('\n').forEach((text, i) => {
        if (!TRACKING_IDS.some(re => re.test(text))) return
        if ((file in TITLE_PINS && TITLE_LINE.test(text)) || file in OTHER_PINS) {
          pinned[file] = (pinned[file] ?? 0) + 1
        } else {
          stray.push(`${file}:${i + 1}: ${text.trim().slice(0, 160)}`)
        }
      })
    }
    expect(stray, `Tracking ids found in frontend files:\n${stray.join('\n')}`).toEqual([])
    expect(pinned, 'A pinned line gained or lost its id: update the pin').toEqual({
      ...TITLE_PINS,
      ...OTHER_PINS
    })
  })
})
