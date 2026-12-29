import { test, expect } from '@playwright/test'
import { HomePage } from './pages'

test.describe('Home Page', () => {
  let homePage: HomePage

  test.beforeEach(async ({ page }) => {
    homePage = new HomePage(page)
    await homePage.goto()
  })

  test.describe('Initial Load', () => {
    test('should load the home page successfully', async ({ page }) => {
      await expect(page).toHaveTitle(/David Dashti/)
    })

    test('should display the hero section', async () => {
      await homePage.verifyHeroSection()
    })

    test('should display the navigation bar', async () => {
      await homePage.verifyNavigation()
    })

    test('should have all main sections', async () => {
      await homePage.verifySectionsExist()
    })
  })

  test.describe('Navigation', () => {
    test('should navigate to different sections via nav links', async ({ page }) => {
      // Click on About link if it exists
      const aboutLink = page.locator('nav a[href*="about"], nav a:has-text("About")')
      if ((await aboutLink.count()) > 0) {
        await aboutLink.first().click()
        // Wait for scroll animation to complete
        await page.waitForFunction(() => window.scrollY > 0, { timeout: 5000 })
        const scrollY = await page.evaluate(() => window.scrollY)
        expect(scrollY).toBeGreaterThan(0)
      }
    })

    test('should have working external links with correct attributes', async ({ page }) => {
      const externalLinks = page.locator('a[target="_blank"]')
      const count = await externalLinks.count()

      // Skip if no external links found
      if (count === 0) {
        return
      }

      const linksWithoutProperRel: string[] = []
      for (let i = 0; i < count; i++) {
        const link = externalLinks.nth(i)
        // External links should have rel="noopener noreferrer" for security
        const rel = await link.getAttribute('rel')
        const href = await link.getAttribute('href')
        if (!rel || !rel.includes('noopener')) {
          linksWithoutProperRel.push(href || `link-${i}`)
        }
      }

      // ALL external links must have proper rel attribute for security
      expect(
        linksWithoutProperRel,
        `External links missing rel="noopener": ${linksWithoutProperRel.join(', ')}`
      ).toHaveLength(0)
    })
  })

  test.describe('Theme Toggle', () => {
    test('should toggle between light and dark themes', async ({ page }) => {
      const themeToggle = page.locator('[data-testid="theme-toggle"]')

      if ((await themeToggle.count()) > 0) {
        const html = page.locator('html')
        const initialTheme = await html.getAttribute('data-theme')

        await themeToggle.first().click()
        // Wait for data-theme attribute to change
        await page.waitForFunction(
          initialCls => document.documentElement.getAttribute('data-theme') !== initialCls,
          initialTheme,
          { timeout: 5000 }
        )

        const newTheme = await html.getAttribute('data-theme')
        // Theme should have changed
        expect(newTheme).not.toBe(initialTheme)
      }
    })

    test('should persist theme preference', async ({ page }) => {
      const themeToggle = page.locator('[data-testid="theme-toggle"]')

      if ((await themeToggle.count()) > 0) {
        const html = page.locator('html')
        const initialTheme = await html.getAttribute('data-theme')

        await themeToggle.first().click()
        // Wait for data-theme attribute to change
        await page.waitForFunction(
          initialCls => document.documentElement.getAttribute('data-theme') !== initialCls,
          initialTheme,
          { timeout: 5000 }
        )

        const themeAfterToggle = await html.getAttribute('data-theme')

        // Reload the page
        await page.reload()
        await page.waitForLoadState('domcontentloaded')
        // Wait for theme to be applied from localStorage
        await page.waitForFunction(
          expectedTheme => document.documentElement.getAttribute('data-theme') === expectedTheme,
          themeAfterToggle,
          { timeout: 5000 }
        )

        // Theme should persist (via localStorage)
        const themeAfterReload = await html.getAttribute('data-theme')
        expect(themeAfterReload).toBe(themeAfterToggle)
      }
    })
  })

  test.describe('Responsive Design', () => {
    test('should display correctly on mobile viewport', async ({ page }) => {
      await page.setViewportSize({ width: 375, height: 667 })
      await page.reload()

      // Page should still be functional
      await expect(page.locator('h1')).toBeVisible()

      // Navigation might be collapsed - look for mobile menu toggle
      const mobileMenu = page.locator('[data-testid="mobile-menu-toggle"]')
      if ((await mobileMenu.count()) > 0) {
        await expect(mobileMenu.first()).toBeVisible()
      }
    })

    test('should display correctly on tablet viewport', async ({ page }) => {
      await page.setViewportSize({ width: 768, height: 1024 })
      await page.reload()

      await expect(page.locator('h1')).toBeVisible()
    })

    test('should display correctly on desktop viewport', async ({ page }) => {
      await page.setViewportSize({ width: 1920, height: 1080 })
      await page.reload()

      await expect(page.locator('h1')).toBeVisible()
    })

    // The widths stand on both sides of lg (1024px), where the header's grid
    // changes, down to the narrowest phone.
    for (const width of [320, 375, 768, 1023, 1024, 1920]) {
      test(`header at ${width}px: the name on one line, the buttons at the right edge`, async ({
        page
      }) => {
        await page.setViewportSize({ width, height: 800 })
        const layout = await page.locator('nav.navbar-custom').evaluate(nav => {
          const row = nav.querySelector('.grid') as HTMLElement
          const name = document.createRange()
          name.selectNodeContents(row.querySelector('.navbar-brand') as HTMLElement)
          const buttons = (row.lastElementChild as HTMLElement).getBoundingClientRect()
          const edge =
            row.getBoundingClientRect().right - parseFloat(getComputedStyle(row).paddingRight)
          return {
            nameLines: new Set([...name.getClientRects()].map(rect => Math.round(rect.top))).size,
            buttonsToEdge: Math.round(edge - buttons.right)
          }
        })
        expect(layout).toEqual({ nameLines: 1, buttonsToEdge: 0 })
      })
    }

    // Phones zoomed to 200%: one of 320px lays the page out at 160px, one of
    // 390px at 195px. The name gives way there, not the buttons.
    for (const [width, shown] of [
      [160, false],
      [195, true]
    ] as const) {
      test(`header at ${width}px: both buttons on the screen, the name not under them`, async ({
        page
      }) => {
        await page.setViewportSize({ width, height: 284 })
        for (const button of ['theme-toggle', 'mobile-menu-toggle']) {
          await expect(page.locator(`[data-testid="${button}"]`)).toBeInViewport({ ratio: 0.9 })
        }
        await expect(page.locator('.navbar-brand')).toBeVisible({ visible: shown })
        const room = await page.locator('nav.navbar-custom').evaluate(nav => {
          const name = document.createRange()
          name.selectNodeContents(nav.querySelector('.navbar-brand') as HTMLElement)
          const buttons = nav.querySelector('.grid')?.lastElementChild as HTMLElement
          return buttons.getBoundingClientRect().left - name.getBoundingClientRect().right
        })
        if (shown) expect(room).toBeGreaterThanOrEqual(0)
      })
    }

    // A small phone on its side: the open menu is higher than the screen.
    test('menu on a low screen: its last link can be pressed', async ({ page }) => {
      await page.setViewportSize({ width: 568, height: 320 })
      const menu = page.locator('#navbarNav')
      await page.locator('[data-testid="mobile-menu-toggle"]').click()
      await expect(menu).toHaveClass(/\bshow\b/)
      // Fully open first: while its height grows, the browser can still scroll
      // the menu for the click below, which no visitor can.
      await menu.evaluate(async element => {
        await Promise.all(element.getAnimations().map(animation => animation.finished))
      })
      await page.locator('[data-testid="nav-link-about-mobile"]').click({ timeout: 5000 })
      await expect(menu).not.toHaveClass(/\bshow\b/)
    })

    // These two pages center their text in the height that is left free. On a
    // phone on its side none is, so the text starts at the top padding, which
    // has to clear the fixed header.
    for (const path of ['/', '/404']) {
      test(`${path} on a low screen: the first line starts below the header`, async ({ page }) => {
        await page.setViewportSize({ width: 667, height: 375 })
        await page.goto(path)
        const gap = await page
          .locator('main p')
          .first()
          .evaluate(line => {
            const header = document.querySelector('nav.navbar-custom') as HTMLElement
            return line.getBoundingClientRect().top - header.getBoundingClientRect().bottom
          })
        expect(gap).toBeGreaterThanOrEqual(0)
      })
    }
  })

  test.describe('Hydration', () => {
    test('adopts the prerendered DOM instead of re-rendering it', async ({ page }) => {
      // Tag the server-rendered h1 before any framework code runs.
      // Hydration adopts existing elements, so the tag survives; a
      // hydration bail — or a non-hydrating client mount, as before
      // vite-ssg's `hydration: true` was set — discards the node and
      // renders a fresh, untagged one. That teardown also blanked the
      // page until data arrived whenever __INITIAL_STATE__ was empty
      // (the CI-only `h1Count = 0` failure).
      await page.addInitScript(() => {
        document.addEventListener('DOMContentLoaded', () => {
          document.querySelector('h1')?.setAttribute('data-ssr-node', 'true')
        })
      })
      await page.goto('/')
      // [data-anim] is applied by useIntersectionAnimation in onMounted —
      // the earliest DOM-visible signal that the client app is up.
      await page.locator('[data-anim]').first().waitFor({ state: 'attached' })
      await expect(page.locator('h1[data-ssr-node="true"]')).toBeVisible()
    })
  })

  test.describe('Accessibility', () => {
    test('should have proper heading hierarchy', async ({ page }) => {
      // Instant count, deliberately un-waited: the prerendered HTML must
      // contain exactly one h1 from the first paint onward. This is what
      // caught the hydration teardown in CI.
      const h1Count = await page.locator('h1').count()
      expect(h1Count).toBe(1) // Should have exactly one h1

      // H2s should come after h1
      const headings = await page.locator('h1, h2, h3').all()
      expect(headings.length).toBeGreaterThan(0)
    })

    test('should declare alt on images', async ({ page }) => {
      const images = page.locator('img')
      const count = await images.count()

      for (let i = 0; i < count; i++) {
        const img = images.nth(i)
        const alt = await img.getAttribute('alt')
        const ariaHidden = await img.getAttribute('aria-hidden')

        // Every <img> must declare an alt attribute — meaningful text, or ""
        // for decorative images (the WAI-ARIA pattern; empty alt already
        // removes the image from the a11y tree, so aria-hidden isn't required).
        // A *missing* alt attribute is the failure, not an empty one.
        if (ariaHidden !== 'true') {
          expect(alt).not.toBeNull()
        }
      }
    })

    test('should have focusable interactive elements', async ({ page }) => {
      // Tab through the page
      await page.keyboard.press('Tab')
      const focusedElement = await page.evaluate(() => document.activeElement?.tagName)
      expect(focusedElement).toBeTruthy()
    })

    test('should respect reduced motion preference', async ({ page }) => {
      // Enable reduced motion
      await page.emulateMedia({ reducedMotion: 'reduce' })
      await page.reload()

      // Page should still load correctly
      await expect(page.locator('h1')).toBeVisible()
    })
  })

  test.describe('Performance', () => {
    test('should load within acceptable time', async ({ page }) => {
      const startTime = Date.now()
      await page.goto('/')
      await page.waitForLoadState('domcontentloaded')
      // Wait for main content to be visible
      await page.waitForSelector('h1', { state: 'visible' })
      const loadTime = Date.now() - startTime

      // Page should load within 5 seconds
      expect(loadTime).toBeLessThan(5000)
    })

    test('should not have broken images', async ({ page }) => {
      const images = page.locator('img')
      const count = await images.count()

      for (let i = 0; i < count; i++) {
        const img = images.nth(i)
        // Scroll image into view to trigger lazy loading
        await img.scrollIntoViewIfNeeded()
        // Wait for image to load (either already loaded or wait for load event)
        await img.evaluate((el: HTMLImageElement) => {
          if (el.complete) return Promise.resolve()
          return new Promise(resolve => {
            el.addEventListener('load', resolve, { once: true })
            el.addEventListener('error', resolve, { once: true })
          })
        })
        const naturalWidth = await img.evaluate((el: HTMLImageElement) => el.naturalWidth)
        // Images with 0 naturalWidth are broken
        expect(naturalWidth).toBeGreaterThan(0)
      }
    })
  })

  test.describe('SEO', () => {
    test('should have meta description', async ({ page }) => {
      const metaDescription = page.locator('meta[name="description"]')
      const content = await metaDescription.getAttribute('content')
      expect(content).toBeTruthy()
      expect(content?.length ?? 0).toBeGreaterThan(50)
    })

    test('should have Open Graph tags', async ({ page }) => {
      const ogTitle = page.locator('meta[property="og:title"]')
      const ogDescription = page.locator('meta[property="og:description"]')

      await expect(ogTitle).toBeAttached()
      await expect(ogDescription).toBeAttached()
    })

    test('should have canonical URL', async ({ page }) => {
      const canonical = page.locator('link[rel="canonical"]')
      await expect(canonical).toBeAttached()
    })
  })
})
