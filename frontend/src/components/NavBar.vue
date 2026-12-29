<template>
  <!-- Absolute in print: a fixed box is printed on every sheet, on top of the
       text. The links and buttons stay off paper. -->
  <nav
    class="navbar-custom fixed inset-x-0 top-0 z-50 transition-all duration-300 print:absolute"
    :class="scrolled ? 'navbar-scrolled' : ''"
    data-testid="navbar"
    role="navigation"
    aria-label="Main navigation"
    @keydown.escape="closeMobileMenu"
  >
    <!-- Two columns below lg, three from lg up: the link list is not laid out
         below lg, so in three the right cluster would take the middle one.
         minmax(0, 1fr): on a zoomed phone the name gives way, not the buttons.
         Below 194px the longer of its words has no room beside them. -->
    <div
      class="mx-auto grid max-w-7xl grid-cols-[minmax(0,1fr)_auto] items-center gap-4 px-6 sm:px-8 lg:grid-cols-3 lg:px-12"
    >
      <a
        aria-label="David Dashti - Home"
        class="navbar-brand justify-self-start max-[194px]:invisible"
        href="#hero"
        @click.prevent="scrollToSection('hero')"
      >
        David Dashti
      </a>

      <!-- Desktop nav — center column of the 3-col grid, truly centered
           regardless of brand or actions width. -->
      <ul class="hidden items-center justify-self-center gap-1 lg:flex print:hidden">
        <li v-for="item in navItems" :key="item.href">
          <!-- aria-current is 'location', not 'page'. These are in-page fragment
               links, and on /experience/<id> routeSection() marks 'experience'
               active while that link points at a DIFFERENT document (the
               homepage) — so 'page' asserted "this link IS the current
               document", which was false. ARIA defines 'location' as the current
               place within an environment: the current section on home, the
               current area of the site elsewhere. One token, honest in both. -->
          <a
            class="nav-link"
            :class="{ active: activeSection === item.href }"
            :href="`#${item.href}`"
            :data-testid="`nav-link-${item.href}`"
            :aria-label="`Navigate to ${item.name} section`"
            :aria-current="activeSection === item.href ? 'location' : undefined"
            @click.prevent="scrollToSection(item.href)"
          >
            {{ item.name }}
          </a>
        </li>
      </ul>

      <!-- Right cluster: theme toggle + mobile menu button -->
      <div class="flex items-center justify-self-end gap-2 print:hidden">
        <ThemeToggle />
        <button
          ref="mobileMenuToggle"
          class="navbar-toggler inline-flex h-10 w-10 items-center justify-center rounded-lg text-slate-700 transition-colors hover:bg-slate-100 lg:hidden dark:text-slate-300 dark:hover:bg-slate-800"
          type="button"
          data-testid="mobile-menu-toggle"
          aria-controls="navbarNav"
          :aria-expanded="mobileMenuOpen"
          aria-label="Toggle navigation menu"
          @click="mobileMenuOpen = !mobileMenuOpen"
        >
          <svg
            class="h-5 w-5"
            fill="none"
            stroke="currentColor"
            stroke-width="2"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path
              stroke-linecap="round"
              stroke-linejoin="round"
              :d="mobileMenuOpen ? 'M6 18 18 6M6 6l12 12' : 'M4 7h16M4 12h16M4 17h16'"
            />
          </svg>
        </button>
      </div>
    </div>

    <!-- Mobile menu. Uses .navbar-collapse + .show classes to keep test
         selectors stable and so the existing data-anim/transition CSS
         continues to apply. The DOM stays mounted (max-height collapse)
         so the scroll logic can hide the menu after a link click; `inert`
         while closed removes the five visually-hidden links from the tab
         order and accessibility tree (WCAG 2.4.3/2.4.7) —
         max-h-0 + overflow-hidden alone left them keyboard-activatable. -->
    <div
      id="navbarNav"
      class="navbar-collapse mx-6 mt-2 overflow-hidden border-t border-slate-200 transition-[max-height] duration-300 ease-out lg:hidden dark:border-slate-800 print:hidden"
      :class="mobileMenuOpen ? 'show max-h-96' : 'max-h-0 border-transparent'"
      :inert="!mobileMenuOpen"
    >
      <ul class="flex flex-col gap-1 py-2">
        <li v-for="item in navItems" :key="item.href">
          <a
            class="nav-link block w-full rounded-lg px-4 py-2.5 text-center"
            :class="{ active: activeSection === item.href }"
            :href="`#${item.href}`"
            :data-testid="`nav-link-${item.href}-mobile`"
            :aria-label="`Navigate to ${item.name} section`"
            @click.prevent="scrollToSection(item.href)"
          >
            {{ item.name }}
          </a>
        </li>
      </ul>
    </div>
  </nav>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ThemeToggle from './ThemeToggle.vue'

const route = useRoute()
const router = useRouter()

// On the home route we track which section is in view via scroll; on other
// routes we highlight a static section based on the URL (e.g. /experience/:id
// → highlight 'experience'). isHomeRoute gates scroll-vs-navigate behavior.
const isHomeRoute = computed(() => route.path === '/')
const routeSection = computed(() => {
  if (route.path.startsWith('/experience/') || route.path.startsWith('/company/')) {
    return 'experience'
  }
  return ''
})

interface NavItem {
  name: string
  href: string
}

const scrolled = ref<boolean>(false)
const activeSection = ref<string>('hero')
const mobileMenuOpen = ref<boolean>(false)
const mobileMenuToggle = ref<HTMLButtonElement | null>(null)

// Escape closes the open mobile menu and returns focus to the toggle.
// Bound on the <nav> root, so it only fires while focus is inside the
// navbar — no global key listener needed.
const closeMobileMenu = (): void => {
  if (!mobileMenuOpen.value) return
  mobileMenuOpen.value = false
  mobileMenuToggle.value?.focus()
}

const navItems: NavItem[] = [
  { name: 'Home', href: 'hero' },
  { name: 'Experience', href: 'experience' },
  { name: 'Education', href: 'education' },
  { name: 'Publications', href: 'publications' },
  { name: 'Projects', href: 'projects' },
  // 'OSS' not 'Open Source': the 2-word label is the only nav item that
  // soft-wraps inside the navbar grid's center track at every lg+ width
  { name: 'OSS', href: 'oss' },
  { name: 'About', href: 'about' }
]

// Cache for section elements (avoids repeated DOM queries)
const sectionElementsCache = ref<Map<string, HTMLElement>>(new Map())

// Initialize section element cache
const initSectionCache = (): void => {
  const sectionIds = ['hero', 'experience', 'education', 'publications', 'projects', 'oss', 'about']
  sectionIds.forEach(id => {
    const element = document.getElementById(id)
    if (element) {
      sectionElementsCache.value.set(id, element)
    } else if (import.meta.env.DEV) {
      // Warn in development if expected sections are missing
      console.warn(`[NavBar] Navigation section "${id}" not found in DOM`)
    }
  })
}

// Simple throttle function (avoids adding lodash dependency)
const throttle = (func: () => void, limit: number): (() => void) => {
  let inThrottle = false
  return () => {
    if (!inThrottle) {
      func()
      inThrottle = true
      setTimeout(() => {
        inThrottle = false
      }, limit)
    }
  }
}

// Navigate to a section. On the home route, smooth-scroll in place; on other
// routes, route to /#section — the router's scrollBehavior handles the scroll.
const scrollToSection = (sectionId: string): void => {
  if (!isHomeRoute.value) {
    mobileMenuOpen.value = false
    router.push({ path: '/', hash: `#${sectionId}` })
    return
  }

  let element = sectionElementsCache.value.get(sectionId)
  if (!element) {
    // Cache miss - query DOM and store result for future use
    element = document.getElementById(sectionId) ?? undefined
    if (element) {
      sectionElementsCache.value.set(sectionId, element)
    }
  }
  if (element) {
    // Use the scrolled-state navbar height (cached in --navbar-height by
    // syncNavbarHeight). At any non-hero target the navbar will be in
    // scrolled state at scroll-end, so this matches the final layout
    // exactly. Reading the live (currently-default) height instead would
    // overshoot when scrolling away from the top.
    const navHeightStr = getComputedStyle(document.documentElement).getPropertyValue(
      '--navbar-height'
    )
    const navHeight = parseInt(navHeightStr, 10) || 56
    const elementPosition = element.getBoundingClientRect().top + window.pageYOffset
    const offsetPosition = elementPosition - navHeight

    const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    window.scrollTo({
      top: offsetPosition,
      behavior: prefersReducedMotion ? 'auto' : 'smooth'
    })

    // Update active section
    activeSection.value = sectionId

    // Close mobile menu if open
    mobileMenuOpen.value = false

    // Set focus to target section for accessibility (screen readers)
    // Temporarily set tabindex="-1" to make non-interactive elements focusable
    const hadTabindex = element.hasAttribute('tabindex')
    if (!hadTabindex) {
      element.setAttribute('tabindex', '-1')
    }
    element.focus({ preventScroll: true })
    if (!hadTabindex) {
      // Remove the temporary tabindex on BLUR, not synchronously: stripping
      // tabindex from the currently-focused element blurs it (focus drops to
      // <body>), which un-did the focus() one line up for its entire life.
      element.addEventListener('blur', () => element.removeAttribute('tabindex'), { once: true })
    }
  }
}

// Handle scroll events (uses cached elements for performance)
const handleScroll = (): void => {
  // Update navbar background on scroll
  scrolled.value = window.scrollY > 50

  // Active-section tracking only applies on the home route (sections don't
  // exist on other pages).
  if (!isHomeRoute.value) return

  const scrollPosition = window.scrollY + 100
  const sectionIds = ['hero', 'experience', 'education', 'publications', 'projects', 'oss', 'about']

  for (const sectionId of sectionIds) {
    // Lazy cache fill: v-if sections (#oss renders only once its data
    // arrives — possibly AFTER the mount-time initSectionCache pass, e.g.
    // via the self-heal refetch) would otherwise never be tracked, and a
    // detached element from a re-render would go stale. Re-query on miss
    // or disconnect.
    let element = sectionElementsCache.value.get(sectionId)
    if (!element || !element.isConnected) {
      const fresh = document.getElementById(sectionId)
      if (fresh) {
        sectionElementsCache.value.set(sectionId, fresh)
        element = fresh
      } else {
        element = undefined
      }
    }
    if (element) {
      const { offsetTop, offsetHeight } = element
      // Validate values are finite numbers to prevent comparison issues
      if (
        Number.isFinite(offsetTop) &&
        Number.isFinite(offsetHeight) &&
        scrollPosition >= offsetTop &&
        scrollPosition < offsetTop + offsetHeight
      ) {
        activeSection.value = sectionId
        break
      }
    }
  }
}

// Throttled scroll handler (100ms delay reduces CPU usage significantly)
const throttledHandleScroll = throttle(handleScroll, 100)

// Measures the navbar's scrolled-state height — this is what the navbar
// will be at *any* non-hero scroll target (since scrolling > 50px puts
// it in scrolled state). Using it as the offset everywhere avoids the
// home→experience gap where the navbar is currently tall (default) but
// will shrink mid-scroll, leaving a visible bleed of the previous
// section above the target. Transitions are temporarily disabled so the
// measurement reflects the final layout, not an in-flight intermediate.
const measureScrolledNavHeight = (): number => {
  const navbar = document.querySelector<HTMLElement>('.navbar-custom')
  if (!navbar) return 56
  const origTransition = navbar.style.transition
  navbar.style.transition = 'none'
  const wasScrolled = navbar.classList.contains('navbar-scrolled')
  navbar.classList.add('navbar-scrolled')
  void navbar.offsetHeight
  const h = navbar.getBoundingClientRect().height
  if (!wasScrolled) navbar.classList.remove('navbar-scrolled')
  void navbar.offsetHeight
  navbar.style.transition = origTransition
  return h
}

const syncNavbarHeight = (): void => {
  const h = measureScrolledNavHeight()
  document.documentElement.style.setProperty('--navbar-height', `${Math.round(h)}px`)
}

onMounted(() => {
  // Initialize element cache after DOM is ready
  initSectionCache()
  // Use throttled handler for scroll events
  window.addEventListener('scroll', throttledHandleScroll, { passive: true })
  handleScroll() // Initial check

  syncNavbarHeight()
  // Re-measure on viewport resize (mobile/desktop breakpoints can change
  // navbar dimensions). Scroll-state changes don't affect the value we
  // store — that's the point.
  window.addEventListener('resize', syncNavbarHeight)
})

// When navigating to a non-home route, reflect that in the active-link
// highlight so (e.g.) 'Experience' stays highlighted on /experience/:id.
watch(
  routeSection,
  section => {
    if (section) activeSection.value = section
  },
  { immediate: true }
)

onUnmounted(() => {
  window.removeEventListener('scroll', throttledHandleScroll)
  window.removeEventListener('resize', syncNavbarHeight)
  sectionElementsCache.value.clear()
})
</script>

<style scoped>
/* Layout + chrome. Tailwind utilities in the template handle spacing and
   the dark hover states; this scoped block owns the bits that are easier
   to express in CSS (glassmorphism backdrop, the center-growing nav
   underline, the active-state colors). */

.navbar-custom {
  background: var(--navbar-bg);
  /* The standard property only. The build adds -webkit-backdrop-filter for
     Safari before 18 from its CSS targets (build.target es2022 reaches
     Safari 16.4), so do not hand-write the prefixed line: Lightning CSS,
     Vite 8's CSS minifier, treats the two as one property and the LAST
     declaration replaces the first. With -webkit- written second, the build
     shipped the prefixed form alone; Chromium and Firefox ignore it, and the
     glass lost its blur everywhere but Safari (parcel-bundler/lightningcss
     #785, #1327). scripts/verify-dist-invariants.mjs checks both forms. */
  backdrop-filter: blur(12px);
  border-bottom: 1px solid transparent;
  padding-block: 1rem;
}

.navbar-scrolled {
  background: var(--navbar-bg);
  border-bottom-color: var(--color-border);
  padding-block: 0.5rem;
}

.navbar-brand {
  font-family: var(--font-family-display, inherit);
  font-weight: 600;
  font-size: 1.125rem;
  letter-spacing: -0.025em;
  color: var(--text-primary);
  text-decoration: none;
  transition: color 0.2s ease;
}

.navbar-brand:hover {
  color: var(--primary-500, #3b82f6);
}

.nav-link {
  /* inline-block is load-bearing: as a plain inline box the absolutely
     positioned ::after underline resolves against a collapsed line
     fragment and paints as a detached ~8px dash below the navbar
     (Bootstrap used to supply the block display here). */
  display: inline-block;
  color: var(--text-secondary);
  font-weight: 500;
  font-size: 0.875rem;
  padding: 0.5rem 0.875rem;
  text-decoration: none;
  border-radius: 6px;
  transition: color 0.2s ease;
  position: relative;
}

.nav-link::after {
  content: '';
  position: absolute;
  bottom: 4px;
  left: 50%;
  width: 0;
  height: 2px;
  background: var(--primary-500, #3b82f6);
  border-radius: 1px;
  transition:
    width 0.25s ease,
    left 0.25s ease;
}

/* --primary-600, not 500: #2f88e8 on the white scrolled navbar is 3.61:1
   at 14px — the same WCAG AA hole the footer and global `a` rule had
   (2026-09-05/06). The token gives light #1a6ad1 (5.2:1); the dark
   override below already forces --primary-400 and is unaffected. */
.nav-link:hover {
  color: var(--primary-600, #1a6ad1);
}

.nav-link:hover::after {
  width: 60%;
  left: 20%;
}

.nav-link:focus-visible {
  outline: 2px solid var(--primary-500, #3b82f6);
  outline-offset: 2px;
}

.nav-link.active {
  color: var(--primary-600, #1a6ad1);
  font-weight: 600;
}

.nav-link.active::after {
  width: 60%;
  left: 20%;
}

/* Dark theme overrides. Navbar background, scrolled border, brand color,
   and link colors all swap via theme-aware variables in the base rules
   now — only the brand-blue accent (which intentionally shifts to a
   lighter --primary-400 on dark surfaces) lives here. */
[data-theme='dark'] .navbar-brand:hover,
[data-theme='dark'] .nav-link:hover,
[data-theme='dark'] .nav-link.active {
  color: var(--primary-400);
}

[data-theme='dark'] .nav-link::after,
[data-theme='dark'] .nav-link.active::after {
  background: var(--primary-400);
}

[data-theme='dark'] .nav-link:focus-visible {
  outline-color: var(--primary-400);
}

/* Mobile: the center-growing underline doesn't make sense on full-width
   stacked links — swap to a fill highlight instead. 1023.98px matches the
   template's Tailwind lg: breakpoint (the old 991px was Bootstrap's,
   leaving a 992-1023px band with desktop CSS on the mobile template). */
@media (max-width: 1023.98px) {
  .nav-link::after {
    display: none;
  }

  .nav-link.active {
    background: var(--color-primary-alpha-10);
  }
}

/* A screen lower than the open menu, such as a small phone on its side: the
   menu scrolls, so that its last links can be reached. */
@media (max-height: 24rem) {
  .navbar-collapse.show {
    max-height: calc(100dvh - 7rem);
    overflow-y: auto;
  }
}

@media (prefers-reduced-motion: reduce) {
  .navbar-custom,
  .nav-link,
  .nav-link::after,
  .navbar-toggler {
    transition: none;
  }
}
</style>
