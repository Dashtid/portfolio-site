import { test, expect } from '@playwright/test'

/**
 * Visual regression tests for portfolio site
 * Run with: npm run test:e2e:visual
 * Update baselines with: npm run test:e2e:visual:update
 *
 * These tests capture baseline screenshots of the UI and compare
 * future runs against them to detect unintended visual changes.
 */

// Helper to wait for page to be stable
async function waitForStableUI(page: import('@playwright/test').Page) {
  await page.waitForLoadState('networkidle')
  // Wait for animations and transitions to complete
  await page.waitForTimeout(500)
}

// ---- Hermetic home-page data ----------------------------------------------
// The home page renders whatever /api/v1/* returns (falling back to static
// markup when fetches fail), and the SSG build bakes ANOTHER copy of
// build-time live data into window.__INITIAL_STATE__. Live data changes
// whenever content is edited, and API reachability differs between the
// local rebaseline container and CI — which made baselines
// environment-dependent (CI rendered the 3-card fallback at 544px against
// a 1513px live-data baseline). Fixtures pin the rendered content
// everywhere. Detail-page tests intentionally do NOT use this: they cover
// the SSG-prerendered pages, whose content is baked at build time.
const FIXTURE_COMPANIES = [
  {
    id: 'fixture-hermes',
    name: 'Hermes Medical Solutions',
    title: 'QA/RA & Security Specialist',
    description:
      'Ensuring NIS2/ISO 27001 compliance, regulatory clearance, and V&V processes for medical software solutions.',
    detailed_description: null,
    logo_url: null,
    start_date: '2024-05-01T00:00:00Z',
    end_date: null,
    location: 'Stockholm, Sweden',
    website: 'https://example.com',
    // Media leads every experience page — the primary fixture carries BOTH
    // embeds so the baselines cover the two-column media grid. URLs must
    // satisfy useEmbedValidator (www host + embed path). The baselines show
    // the click-to-load placeholders; the video ids have YouTube's
    // 11-character shape, so the placeholder's watch link renders too. Only
    // the click test in Detail Pages loads the frames, from the blank
    // documents useHermeticHome serves for both hosts.
    video_url: 'https://www.youtube-nocookie.com/embed/fixtureVid1',
    video_title: 'Fixture Product Video',
    map_url: 'https://www.google.com/maps/embed?pb=fixture-location',
    map_title: 'Fixture HQ Location',
    technologies: ['ISO 27001', 'NIS2', 'DICOM'],
    responsibilities: ['Regulatory compliance', 'Security assessments'],
    // Primary fixture carries outcomes so the baselines cover the Outcomes
    // panel; the other fixtures omit the field to pin the absent state.
    outcomes: [
      'Delivered premarket security documentation for regulatory submissions',
      'Stood up secure development lifecycle processes'
    ],
    order_index: 1
  },
  {
    id: 'fixture-philips',
    name: 'Philips Healthcare',
    title: 'Incident Support Specialist, Nordics',
    description:
      'Level 1 support for Intellispace Portal and Cardiovascular in the Nordics and UK/Ireland, troubleshooting incidents and supporting deployments.',
    detailed_description: null,
    logo_url: null,
    start_date: '2022-03-01T00:00:00Z',
    end_date: '2024-05-01T00:00:00Z',
    location: 'Stockholm, Sweden',
    website: null,
    // Video-only (null title exercises the `${name} Video` caption
    // fallback): pins the single-media md:max-w-xl layout state, which the
    // two-embed primary fixture cannot reach.
    video_url: 'https://www.youtube-nocookie.com/embed/fixtureVid2',
    video_title: null,
    map_url: null,
    map_title: null,
    technologies: ['PACS', 'HL7'],
    responsibilities: [],
    order_index: 2
  },
  {
    id: 'fixture-karolinska',
    name: 'Karolinska University Hospital',
    title: 'Biomedical Engineer, Medical Imaging and Physiology',
    description:
      'First-line support for imaging equipment fleet, incident management for RIS/PACS systems, working with GE, Philips, and Siemens solutions.',
    detailed_description: null,
    logo_url: null,
    start_date: '2021-06-01T00:00:00Z',
    end_date: '2021-12-01T00:00:00Z',
    location: 'Stockholm, Sweden',
    website: null,
    video_url: null,
    video_title: null,
    map_url: null,
    map_title: null,
    technologies: [],
    responsibilities: [],
    order_index: 3
  },
  {
    // Pre-2020: exercises the 'Earlier' collapse in every home
    // baseline — without one, a regression dropping the Earlier list would
    // produce zero-pixel visual diffs forever.
    id: 'fixture-scania',
    name: 'Scania Group',
    title: 'Technician, Engine Analysis',
    description: 'Engine troubleshooting from case intake to resolution.',
    detailed_description: null,
    logo_url: null,
    start_date: '2016-06-01T00:00:00Z',
    end_date: '2016-08-01T00:00:00Z',
    location: 'Södertälje, Sweden',
    website: null,
    video_url: null,
    video_title: null,
    map_url: null,
    map_title: null,
    technologies: [],
    responsibilities: [],
    order_index: 4
  }
]

const FIXTURE_EDUCATION = [
  {
    id: 'fixture-comptia',
    institution: 'CompTIA',
    degree: 'Security+ Certification',
    field_of_study: 'Cybersecurity',
    start_date: '2025-10-01T00:00:00Z',
    end_date: '2026-01-01T00:00:00Z',
    description:
      'Industry-standard certification covering network security, threats, vulnerabilities, and risk management.',
    location: null,
    logo_url: null,
    is_certification: true,
    certificate_number: null,
    certificate_url: 'https://example.com/cert',
    order_index: 1
  },
  {
    id: 'fixture-kth',
    institution: 'KTH Royal Institute of Technology',
    degree: 'M.Sc. Medical Engineering',
    field_of_study: 'Medical Technology and Bioengineering',
    start_date: '2017-08-01T00:00:00Z',
    end_date: '2022-06-01T00:00:00Z',
    description:
      'Specialized in medical imaging, signal processing, and healthcare informatics. Thesis on AI-driven diagnostic systems.',
    location: 'Stockholm, Sweden',
    logo_url: null,
    is_certification: false,
    certificate_number: null,
    certificate_url: null,
    order_index: 2
  },
  {
    id: 'fixture-lund',
    institution: 'Lund University',
    degree: 'B.Sc. Biomedical Engineering (Exchange)',
    field_of_study: 'Biomedical Engineering',
    start_date: '2020-01-01T00:00:00Z',
    end_date: '2021-06-01T00:00:00Z',
    description: 'Exchange program focusing on medical device development and regulatory affairs.',
    location: 'Lund, Sweden',
    logo_url: null,
    is_certification: false,
    certificate_number: null,
    certificate_url: null,
    order_index: 3
  }
]

// The Projects section renders these SERVER-SIDE. With projects stubbed as
// `[]` the whole section has ZERO visual coverage — a regression that emptied
// it would produce a zero-pixel diff, which is the same blind spot the OSS
// strip fixture below exists to close. Two entries: one with technologies,
// one without, so both card shapes are pinned.
const FIXTURE_PROJECTS = [
  {
    id: 'fixture-subvectors',
    name: 'subvectors',
    description:
      'Cited, versioned conformance vectors for CI/CD OIDC trust decisions — the answer key for whether a workload-identity trust condition actually matches.',
    detailed_description: null,
    technologies: ['Python', 'OIDC', 'GitHub Actions'],
    github_url: 'https://github.com/Dashtid/subvectors',
    live_url: null,
    image_url: null,
    featured: true,
    order_index: 1
  },
  {
    id: 'fixture-no-tech',
    name: 'Fixture Project',
    description: 'A featured project with no technology tags — pins the chip-less card shape.',
    detailed_description: null,
    technologies: [],
    github_url: 'https://github.com/Dashtid/portfolio-site',
    live_url: null,
    image_url: null,
    featured: true,
    order_index: 2
  }
]

const FIXTURE_DOCUMENTS = [
  {
    id: 'fixture-thesis-msc',
    title: 'Master Thesis: Improving Quality Assurance of Radiology Equipment',
    description:
      'Research conducted at KTH in collaboration with SoftPro Medical Solutions on QA processes for radiology equipment.',
    document_type: 'thesis',
    file_path: 'documents/fixture-msc.pdf',
    file_size: 3900000,
    file_url: '/media/fixture-msc.pdf',
    published_date: '2020-06-01T00:00:00Z',
    created_at: '2020-06-01T00:00:00Z',
    order_index: 1
  },
  {
    id: 'fixture-thesis-bsc',
    title: 'Bachelor Thesis: Processing Data from Ergonomics Measurements',
    description:
      'Research project on user-friendly data processing methods for ergonomics measurements using inclinometer sensors.',
    document_type: 'thesis',
    file_path: 'documents/fixture-bsc.pdf',
    file_size: 1230000,
    file_url: '/media/fixture-bsc.pdf',
    published_date: '2015-06-01T00:00:00Z',
    created_at: '2015-06-01T00:00:00Z',
    order_index: 2
  }
]

const FIXTURE_GITHUB_STATS = {
  username: 'Dashtid',
  avatar_url: null,
  bio: 'QA/RA & Security Specialist',
  public_repos: 12,
  followers: 5,
  following: 7,
  total_stars: 17,
  total_forks: 3,
  total_watchers: 0,
  top_languages: [
    { name: 'Python', percentage: 69.6 },
    { name: 'PowerShell', percentage: 13 },
    { name: 'TypeScript', percentage: 6.3 },
    { name: 'Vue', percentage: 5.1 }
  ],
  featured_repos: [
    {
      name: 'subvectors',
      description:
        'GitHub Actions → AWS OIDC trust-policy scanner: catches over-broad CI/CD cloud access in a pull request.',
      html_url: 'https://github.com/Dashtid/subvectors',
      language: 'Python',
      stars: 12,
      forks: 3
    },
    {
      name: 'fixture-tool',
      description: 'Fixture repository with a one-line description for the card.',
      html_url: 'https://github.com/Dashtid/fixture-tool',
      language: 'PowerShell',
      stars: 5,
      forks: 0
    },
    {
      name: 'portfolio-site',
      description: 'This site: Vue 3 + FastAPI portfolio with CI/CD on Fly.io and Vercel.',
      html_url: 'https://github.com/Dashtid/portfolio-site',
      language: 'Vue',
      stars: 0,
      forks: 0
    }
  ]
}

// Registered LAST-wins in Playwright: the catch-all abort goes first so
// any unmocked /api/v1/* call fails fast (no NetworkFirst timeouts), then
// the fixture fulfillments take precedence for the known endpoints.
function useHermeticHome() {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      // Ignore the SSG-baked hydration payload — it embeds build-time
      // live data that varies between environments and over time.
      Object.defineProperty(window, '__INITIAL_STATE__', {
        get: () => undefined,
        set: () => {
          /* discard the SSG payload */
        }
      })
      // Wipe the prerendered DOM too: it embeds the same build-time data,
      // and with vite-ssg hydration enabled the app would try to hydrate
      // it against a client render built from the fixtures below — a
      // structural mismatch that can crash Vue's recovery ("null
      // nextSibling") into the ErrorBoundary. An empty #app makes Vue
      // fall back to a clean client mount, which is exactly what these
      // hermetic baselines capture. readystatechange(interactive) fires
      // after parsing but BEFORE deferred module scripts execute, so the
      // wipe always beats the app mount.
      document.addEventListener('readystatechange', () => {
        if (document.readyState === 'interactive') {
          document.getElementById('app')?.replaceChildren()
        }
      })
    })
    await page.route('**/api/v1/**', route => route.abort())
    await page.route('**/api/v1/companies', route => route.fulfill({ json: FIXTURE_COMPANIES }))
    await page.route('**/api/v1/companies/*', route => {
      const id = new URL(route.request().url()).pathname.split('/').pop()
      const company = FIXTURE_COMPANIES.find(c => c.id === id)
      if (company) return route.fulfill({ json: company })
      return route.fulfill({ status: 404, json: { detail: 'Company not found' } })
    })
    await page.route('**/api/v1/education', route => route.fulfill({ json: FIXTURE_EDUCATION }))
    await page.route('**/api/v1/documents', route => route.fulfill({ json: FIXTURE_DOCUMENTS }))
    await page.route('**/api/v1/skills', route => route.fulfill({ json: [] }))
    await page.route('**/api/v1/projects', route => route.fulfill({ json: FIXTURE_PROJECTS }))
    // Two fixture PRs so the Open Source strip renders in
    // every home baseline (never leave a new section with
    // zero visual coverage).
    await page.route('**/api/v1/oss/contributions', route =>
      route.fulfill({
        json: [
          {
            repoNameWithOwner: 'anchore/syft',
            number: 4963,
            title: 'fix(dpkg): extract License field for opkg/ipkg entries',
            url: 'https://github.com/anchore/syft/pull/4963',
            mergedAt: '2026-06-15T20:15:32Z'
          },
          {
            repoNameWithOwner: 'DefectDojo/django-DefectDojo',
            number: 15013,
            title: 'Add Garak (NVIDIA LLM vulnerability scanner) parser',
            url: 'https://github.com/DefectDojo/django-DefectDojo/pull/15013',
            mergedAt: '2026-06-23T00:00:00Z'
          }
        ]
      })
    )
    await page.route('**/api/v1/github/stats/*', route =>
      route.fulfill({ json: FIXTURE_GITHUB_STATS })
    )
    await page.route('**/api/v1/analytics/**', route => route.fulfill({ json: { status: 'ok' } }))
    // The fixture media embeds above resolve to real third-party hosts, which
    // a frame requests once its placeholder is clicked — fulfill them with an
    // empty document so no request leaves the test and a loaded frame is a
    // deterministic blank (an abort would paint Chromium's subframe error
    // page instead; YouTube/Maps chrome is not ours to baseline either way).
    await page.route('https://www.youtube-nocookie.com/**', route =>
      route.fulfill({ contentType: 'text/html', body: '' })
    )
    await page.route('https://www.google.com/maps/**', route =>
      route.fulfill({ contentType: 'text/html', body: '' })
    )
  })
}

test.describe('Visual Regression Tests', () => {
  test.describe('Home Page Sections', () => {
    useHermeticHome()

    // Hero tests emulate reduced motion so the baselines are
    // deterministic end states — the light trace renders fully drawn and
    // the dark Canvas2D field renders its seeded static t=0 frame,
    // instead of the diff budget absorbing animation timing.
    test('hero section - light mode', async ({ page }) => {
      await page.emulateMedia({ reducedMotion: 'reduce' })
      await page.goto('/')
      await waitForStableUI(page)
      await expect(page.locator('#hero')).toHaveScreenshot('hero-light.png')
    })

    test('hero section - dark mode', async ({ page }) => {
      await page.emulateMedia({ reducedMotion: 'reduce' })
      await page.goto('/')
      await waitForStableUI(page)
      // Toggle to dark mode. Hard visibility assert: an if-visible guard
      // here silently baselines LIGHT mode as the dark baseline whenever
      // the toggle goes missing.
      const themeToggle = page.locator('[data-testid="theme-toggle"]')
      await expect(themeToggle).toBeVisible()
      await themeToggle.click()
      await page.waitForTimeout(300)
      // Non-snapshot smoke: the dark motif canvas must be
      // mounted — a regression that silently dropped the field would
      // otherwise just look like a "cleaner" baseline.
      await expect(page.locator('[data-testid="hero-field"]')).toBeAttached()
      await expect(page.locator('#hero')).toHaveScreenshot('hero-dark.png')
    })

    test('experience section', async ({ page }) => {
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.locator('#experience').scrollIntoViewIfNeeded()
      // Wait for scroll animations
      await page.waitForTimeout(800)
      await expect(page.locator('#experience')).toHaveScreenshot('experience.png')
    })

    test('education section', async ({ page }) => {
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.locator('#education').scrollIntoViewIfNeeded()
      await page.waitForTimeout(800)
      await expect(page.locator('#education')).toHaveScreenshot('education.png')
    })

    test('projects section', async ({ page }) => {
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.locator('#projects').scrollIntoViewIfNeeded()
      await page.waitForTimeout(800)
      await expect(page.locator('#projects')).toHaveScreenshot('projects.png')
    })

    test('about section', async ({ page }) => {
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.locator('#about').scrollIntoViewIfNeeded()
      await page.waitForTimeout(800)
      await expect(page.locator('#about')).toHaveScreenshot('about.png')
    })

    test('footer section', async ({ page }) => {
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight))
      await page.waitForTimeout(500)
      await expect(page.locator('footer')).toHaveScreenshot('footer.png')
    })
  })

  test.describe('Responsive Breakpoints', () => {
    useHermeticHome()

    test('mobile viewport (375px)', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 667 })
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(500)
      await expect(page).toHaveScreenshot('home-mobile.png', { fullPage: true })
    })

    test('tablet viewport (768px)', async ({ page }) => {
      await page.setViewportSize({ width: 768, height: 1024 })
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(500)
      await expect(page).toHaveScreenshot('home-tablet.png', { fullPage: true })
    })

    test('desktop viewport (1920px)', async ({ page }) => {
      await page.setViewportSize({ width: 1920, height: 1080 })
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(500)
      await expect(page).toHaveScreenshot('home-desktop.png', { fullPage: true })
    })

    // Functional (non-snapshot): beside a logo, a one-word name is wider than
    // its card at 320px. It breaks there instead of widening the page, which
    // would then scroll sideways (WCAG 1.4.10 Reflow); where the card holds it,
    // it stands whole.
    for (const [width, lines] of [
      [320, 2],
      [344, 1]
    ]) {
      test(`a long name in a card at ${width}px: lines and page width`, async ({ page }) => {
        await page.route('**/api/v1/education', route =>
          route.fulfill({
            json: [
              {
                ...FIXTURE_EDUCATION[1],
                institution: 'Företagsuniversitetet',
                logo_url: '/images/foretagsuniversitet.png'
              }
            ]
          })
        )
        await page.setViewportSize({ width, height: 700 })
        await page.goto('/')
        // The picture first: the built-in cards, which stand here until the
        // answer is in, have none.
        await expect(page.locator('.education-card img')).toBeAttached()
        const name = page.locator('.education-institution')
        await expect(name).toHaveText('Företagsuniversitetet')
        const layout = await name.evaluate(heading => {
          const text = document.createRange()
          text.selectNodeContents(heading)
          return {
            lines: new Set([...text.getClientRects()].map(rect => Math.round(rect.top))).size,
            page: document.documentElement.scrollWidth
          }
        })
        expect(layout).toEqual({ lines, page: width })
      })
    }
  })

  test.describe('Component States', () => {
    useHermeticHome()

    test('navigation bar', async ({ page }) => {
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await expect(page.locator('nav.navbar-custom')).toHaveScreenshot('nav-default.png')
    })

    test('navigation bar - scrolled', async ({ page }) => {
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      // Scroll down to trigger navbar style change
      await page.evaluate(() => window.scrollTo(0, 200))
      await page.waitForTimeout(300)
      await expect(page.locator('nav.navbar-custom')).toHaveScreenshot('nav-scrolled.png')
    })

    test('theme toggle states', async ({ page }) => {
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      // Hard assert (not if-visible): a missing toggle must fail the test,
      // not skip both snapshots forever.
      const themeToggle = page.locator('[data-testid="theme-toggle"]')
      await expect(themeToggle).toBeVisible()
      await expect(themeToggle).toHaveScreenshot('theme-toggle-light.png')
      await themeToggle.click()
      await page.waitForTimeout(300)
      await expect(themeToggle).toHaveScreenshot('theme-toggle-dark.png')
    })
  })

  test.describe('Interactive Elements', () => {
    useHermeticHome()

    test('experience card hover state', async ({ page }) => {
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.locator('#experience').scrollIntoViewIfNeeded()
      await page.waitForTimeout(800)

      const card = page.locator('.experience-card').first()
      await card.waitFor({ state: 'visible' })
      await card.hover()
      await page.waitForTimeout(300)
      await expect(card).toHaveScreenshot('experience-card-hover.png')
    })

    test('project card hover state', async ({ page }) => {
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.locator('#projects').scrollIntoViewIfNeeded()
      await page.waitForTimeout(800)

      const card = page.locator('.project-card').first()
      await card.waitFor({ state: 'visible' })
      await card.hover()
      await page.waitForTimeout(300)
      await expect(card).toHaveScreenshot('project-card-hover.png')
    })
  })

  test.describe('Detail Pages', () => {
    useHermeticHome()

    // Fixture IDs resolve through the SPA fallback + the mocked
    // /companies/:id endpoint — fully hermetic, unlike the previous
    // live-API IDs whose SSG-baked content changed with every content
    // edit and whose real network calls timed out on networkidle in CI.
    const primaryId = 'fixture-hermes'
    const secondaryId = 'fixture-philips'

    // Skip entrance animations — useIntersectionAnimation jumps elements
    // straight to visible under prefers-reduced-motion. Without this the
    // screenshots race the staggered reveal transitions and flake.
    test.beforeEach(async ({ page }) => {
      await page.emulateMedia({ reducedMotion: 'reduce' })
    })

    test('experience detail page - primary', async ({ page }) => {
      await page.goto(`/experience/${primaryId}`)
      await waitForStableUI(page)
      await expect(page).toHaveScreenshot('experience-detail-primary.png', { fullPage: true })
    })

    test('experience detail page - secondary', async ({ page }) => {
      await page.goto(`/experience/${secondaryId}`)
      await waitForStableUI(page)
      await expect(page).toHaveScreenshot('experience-detail-secondary.png', { fullPage: true })
    })

    test('experience detail page - mobile viewport', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 667 })
      await page.goto(`/experience/${primaryId}`)
      await waitForStableUI(page)
      await expect(page).toHaveScreenshot('experience-detail-mobile.png', { fullPage: true })
    })

    test('experience detail page - dark mode', async ({ page }) => {
      await page.goto(`/experience/${primaryId}`)
      await waitForStableUI(page)
      // Hard visibility assert — see the hero dark-mode note: an if-visible
      // guard silently captures light mode as this dark baseline.
      const themeToggle = page.locator('[data-testid="theme-toggle"]')
      await expect(themeToggle).toBeVisible()
      await themeToggle.click()
      await page.waitForTimeout(300)
      await expect(page).toHaveScreenshot('experience-detail-dark.png', { fullPage: true })
    })

    // Functional (non-snapshot): the media placeholders request nothing from
    // YouTube or Google until their button is pressed, and each press loads
    // its own frame only. The frames get useHermeticHome's blank documents.
    test('experience detail page - media loads only after a click', async ({ page }) => {
      const thirdParty: string[] = []
      page.on('request', request => {
        if (/youtube|ytimg|googlevideo|google/.test(new URL(request.url()).hostname)) {
          thirdParty.push(request.url())
        }
      })
      await page.goto(`/experience/${primaryId}`)
      await waitForStableUI(page)
      await expect(page.locator('.embed-facade')).toHaveCount(2)
      await expect(page.locator('iframe')).toHaveCount(0)
      expect(thirdParty).toEqual([])

      await page.getByRole('button', { name: 'Play video: Fixture Product Video' }).click()
      const video = page.locator(
        'iframe[src^="https://www.youtube-nocookie.com/embed/fixtureVid1"]'
      )
      await expect(video).toHaveAttribute('src', /[?&]autoplay=1(&|$)/)
      await expect(video).toBeFocused()
      await expect.poll(() => thirdParty.length).toBeGreaterThan(0)
      expect(
        thirdParty.filter(url => !url.startsWith('https://www.youtube-nocookie.com/'))
      ).toEqual([])

      await page.getByRole('button', { name: 'Show map: Fixture HQ Location' }).click()
      const map = page.locator(
        'iframe[src^="https://www.google.com/maps/embed?pb=fixture-location"]'
      )
      await expect(map).toBeFocused()
      await expect
        .poll(() => thirdParty.some(url => url.startsWith('https://www.google.com/')))
        .toBe(true)
      await expect(page.locator('.embed-facade')).toHaveCount(0)

      // Nothing keeps the clicks, so a reload starts both placeholders over:
      // the notices and /privacy name the reload as the way to switch off.
      await page.reload()
      await waitForStableUI(page)
      await expect(page.locator('.embed-facade')).toHaveCount(2)
      await expect(page.locator('iframe')).toHaveCount(0)
    })
  })

  // Functional (non-snapshot) guard: the ONLY test that exercises the real
  // IntersectionObserver reveal on the detail page. Every other detail test
  // emulates reduced motion, which makes useIntersectionAnimation jump
  // straight to visible without ever constructing an observer — so a broken
  // observer path (selector typo, threshold change, [data-anim] CSS drift)
  // would blank the page for default-motion visitors while all suites
  // stayed green. Asserts the data-anim attribute (not toBeVisible():
  // Playwright treats opacity:0 as visible).
  test.describe('Detail Page Reveal', () => {
    useHermeticHome()

    test('entrance animation reveals sections without reduced motion', async ({ page }) => {
      await page.goto('/experience/fixture-hermes')
      await page.waitForSelector('[data-anim]', { state: 'attached' })

      // Above-the-fold header section reveals on its own
      await expect(page.locator('header.experience-section')).toHaveAttribute(
        'data-anim',
        'visible'
      )

      // A below-the-fold section reveals once scrolled into view
      const lastSection = page.locator('section.experience-section').last()
      await lastSection.scrollIntoViewIfNeeded()
      await expect(lastSection).toHaveAttribute('data-anim', 'visible')
    })
  })

  test.describe('Error States', () => {
    useHermeticHome()

    test('404 page - invalid experience', async ({ page }) => {
      await page.goto('/experience/nonexistent-company')
      await waitForStableUI(page)
      // Capture whatever error/not found state is displayed
      await expect(page).toHaveScreenshot('experience-not-found.png', { fullPage: true })
    })
  })

  test.describe('Print Styles', () => {
    useHermeticHome()

    test('home page print view', async ({ page }) => {
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.emulateMedia({ media: 'print' })
      await page.waitForTimeout(300)
      await expect(page).toHaveScreenshot('home-print.png', { fullPage: true })
    })

    // Functional (non-snapshot): what someone gets who prints a page or saves
    // it as PDF.
    test('home page on paper: nothing fixed, which every sheet would repeat', async ({ page }) => {
      await page.goto('/')
      await waitForStableUI(page)
      await page.evaluate(() => window.scrollTo(0, 900))
      await expect(page.locator('[data-testid="back-to-top"]')).toBeVisible()
      await page.emulateMedia({ media: 'print' })
      const fixed = await page.evaluate(() =>
        Array.from(document.querySelectorAll('body *'))
          .filter(element => element.getClientRects().length > 0)
          .filter(element => getComputedStyle(element).position === 'fixed')
          .map(element => element.getAttribute('class'))
      )
      expect(fixed).toEqual([])
    })

    for (const path of ['/', '/experience/fixture-hermes']) {
      test(`${path} on paper: every part is there without a scroll`, async ({ page }) => {
        await page.goto(path)
        await page.waitForSelector('[data-anim="hidden"]', { state: 'attached' })
        await page.emulateMedia({ media: 'print' })
        const missing = await page.evaluate(() =>
          Array.from(document.querySelectorAll('[data-anim]'))
            .filter(part => getComputedStyle(part).opacity !== '1')
            .map(part => part.textContent?.trim().slice(0, 40))
        )
        expect(missing).toEqual([])
        // This one waits for a scroll before it loads anything.
        await expect(page.locator('.github-stats .loading-spinner')).toBeHidden()
      })

      // Compared element by element, at a width where the rules from lg up
      // apply and at that of upright A4. A dark rule that reaches paper and
      // sets one of these properties shows up here by name.
      test(`${path} on paper: the dark theme prints like the light one`, async ({ page }) => {
        const looks = async () => {
          const found: string[] = []
          for (const width of [1280, 718]) {
            await page.setViewportSize({ width, height: 900 })
            const elements = await page.evaluate(() =>
              Array.from(document.querySelectorAll('body *'))
                .filter(element => element.getClientRects().length > 0)
                .map(element => {
                  const style = getComputedStyle(element)
                  return [
                    `${element.tagName} ${element.getAttribute('class') ?? ''}`,
                    style.color,
                    style.backgroundColor,
                    style.backgroundImage,
                    style.borderTopColor,
                    style.boxShadow,
                    style.filter,
                    style.opacity
                  ].join(' | ')
                })
            )
            found.push(...elements)
          }
          return found
        }
        await page.goto(path)
        await waitForStableUI(page)
        await page.emulateMedia({ media: 'print' })
        const light = await looks()

        await page.emulateMedia({ media: 'screen' })
        await page.locator('[data-testid="theme-toggle"]').click()
        await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
        await page.emulateMedia({ media: 'print' })
        expect(await looks()).toEqual(light)
      })
    }
  })

  test.describe('Reduced Motion', () => {
    useHermeticHome()

    test('home page with reduced motion', async ({ page }) => {
      await page.emulateMedia({ reducedMotion: 'reduce' })
      await page.goto('/')
      await page.waitForLoadState('networkidle')
      await page.waitForTimeout(300)
      await expect(page).toHaveScreenshot('home-reduced-motion.png', { fullPage: true })
    })
  })
})
