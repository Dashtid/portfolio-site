<template>
  <div class="portfolio-home">
    <!-- Navigation Bar -->
    <NavBar />

    <!-- Main content area for accessibility -->
    <main id="main-content" role="main" tabindex="-1">
      <!-- Hero Section: typography-led, left-aligned on a
           12-col grid. Light mode = engineering-paper dot grid + a
           self-drawing signal trace through labeled lifecycle gates;
           dark mode = seeded Canvas2D signal field + a CSS radial glow
           behind the headline (present at SSG first paint, so the page
           is never flat black before hydration). -->
      <section
        id="hero"
        class="hero-section relative flex min-h-screen items-center overflow-hidden bg-white pb-24 pt-20 dark:bg-slate-950"
      >
        <!-- Light: dot grid, radially masked so it reads as paper, not
             wallpaper. Pure CSS — no JS required for first paint. -->
        <div
          class="pointer-events-none absolute inset-0 z-0 opacity-60 [background-image:radial-gradient(circle,#cbd5e1_1px,transparent_1px)] [background-size:26px_26px] [mask-image:radial-gradient(ellipse_75%_65%_at_55%_42%,black,transparent)] dark:hidden"
          aria-hidden="true"
        ></div>

        <!-- Dark: radial glow behind the headline (CSS, SSG-safe) -->
        <div
          class="pointer-events-none absolute -left-32 top-1/4 z-0 hidden h-[36rem] w-[64rem] [background-image:radial-gradient(closest-side,rgba(47,136,232,0.16),transparent)] dark:block"
          aria-hidden="true"
        ></div>
        <!-- Dark: seeded Canvas2D field (~2KB) — replaced the 122KB gzip
             three.js starfield whose output measured below perceptual
             threshold. Renders a static frame under reduced motion.
             heroCanvasReady gates it to post-mount: the SSG pass bakes the
             LIGHT page (no canvas), so v-if="isDark" alone made every
             dark-preference client hydrate against unexpected DOM
             ("Hydration completed but contains mismatches"). The CSS glow
             above covers first paint either way. -->
        <CanvasHeroField v-if="heroCanvasReady && isDark" key="dark" />

        <div
          class="relative z-[2] mx-auto grid w-full max-w-7xl items-center gap-12 px-6 sm:px-8 lg:grid-cols-12 lg:gap-8 lg:px-12"
        >
          <div class="lg:col-span-7">
            <p
              class="font-mono text-xs uppercase tracking-[0.2em] text-slate-500 dark:text-slate-400"
            >
              David Dashti · Product Security
            </p>

            <h1
              class="custom-hero-title mt-5 max-w-[16ch] text-balance text-hero font-semibold text-slate-900 dark:text-white"
            >
              Product security for medical software<span
                class="text-primary-600 dark:text-primary-400"
                >.</span
              >
            </h1>

            <p
              class="custom-hero-lead mt-6 max-w-xl text-balance text-base font-light leading-relaxed text-slate-600 sm:text-lg dark:text-slate-400"
            >
              Securing regulated medical software from design through market clearance. QA/RA &amp;
              Security Specialist at Hermes Medical Solutions, Stockholm.
            </p>

            <div class="mt-8 flex flex-wrap items-center gap-3">
              <a
                href="https://www.linkedin.com/in/david-dashti/"
                target="_blank"
                rel="noopener noreferrer"
                class="inline-flex items-center gap-2 rounded-lg bg-primary-600 px-5 py-2.5 text-sm font-medium text-white transition-colors hover:bg-primary-700 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-500 dark:bg-primary-500 dark:text-slate-950 dark:hover:bg-primary-400"
                aria-label="Connect on LinkedIn (opens in new tab)"
                @click="trackOutbound('linkedin', 'hero')"
              >
                Connect on LinkedIn
              </a>
              <a
                href="https://github.com/Dashtid"
                target="_blank"
                rel="noopener noreferrer"
                class="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-5 py-2.5 text-sm font-medium text-slate-700 transition-colors hover:border-primary-400/60 hover:text-primary-600 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-500 dark:border-slate-800 dark:text-slate-200 dark:hover:border-primary-400/40 dark:hover:text-primary-400"
                aria-label="GitHub profile (opens in new tab)"
                @click="trackOutbound('github', 'hero')"
              >
                GitHub
              </a>
            </div>

            <!-- Proof row, retyped into the hero layout.
                 The slate-500/dark:slate-400 pairing is deliberate and must
                 not be flipped back: at 11px this is normal-size text needing
                 4.5:1, and the inverted pair (slate-400 on white) measured
                 2.56:1 — the most hiring-relevant line above the fold was the
                 least legible text on the site. Now 4.76:1 light / 7.87:1 dark.
                 Matches the eyebrow above it. -->
            <p
              class="mt-10 font-mono text-[11px] uppercase tracking-[0.18em] text-slate-500 dark:text-slate-400"
            >
              FDA Premarket &middot; IEC 81001-5-1 &middot; EU MDR &middot; Security+
            </p>
          </div>

          <!-- Light-mode motif: self-drawing signal trace through labeled
               lifecycle gates. CSS animates the draw once on load; fully
               drawn under reduced motion. lg-only — mobile and dark mode
               each keep a single quiet backdrop. -->
          <div class="relative hidden lg:col-span-5 lg:block dark:lg:hidden" aria-hidden="true">
            <svg
              class="signal-trace w-full text-slate-300"
              viewBox="0 0 520 400"
              fill="none"
              role="presentation"
            >
              <!-- staircase trace: each gate one step up — design to clearance -->
              <path
                class="trace-path"
                d="M8 330 H74 L138 275 H204 L268 220 H334 L398 165 H464 L512 124"
                stroke="currentColor"
                stroke-width="1.5"
                pathLength="1"
              />
              <g class="trace-nodes">
                <g class="trace-node">
                  <rect x="36" y="325" width="10" height="10" rx="2" class="node-box" />
                  <text x="41" y="352" text-anchor="middle" class="node-label">Threat model</text>
                </g>
                <g class="trace-node">
                  <rect x="166" y="270" width="10" height="10" rx="2" class="node-box" />
                  <text x="171" y="297" text-anchor="middle" class="node-label">Secure SDLC</text>
                </g>
                <g class="trace-node">
                  <rect x="296" y="215" width="10" height="10" rx="2" class="node-box" />
                  <text x="301" y="242" text-anchor="middle" class="node-label">
                    Dynamic testing
                  </text>
                </g>
                <g class="trace-node">
                  <rect x="426" y="160" width="10" height="10" rx="2" class="node-box" />
                  <text x="431" y="187" text-anchor="middle" class="node-label">SBOM</text>
                </g>
                <g class="trace-node">
                  <circle cx="512" cy="124" r="5" class="node-end" />
                  <text x="518" y="106" text-anchor="end" class="node-label node-label-end">
                    Clearance
                  </text>
                </g>
              </g>
            </svg>
          </div>
        </div>

        <!-- The chevron is aria-hidden and this link has no text node, so the
             stroke IS the control: WCAG 1.4.11 wants 3:1 for it. slate-400 on
             the near-white hero measured 2.56:1, and the dot-grid backdrop is
             radially masked away at bottom-centre so nothing compensates.
             Same swap as the credential row above. -->
        <a
          href="#experience"
          class="absolute bottom-8 left-1/2 z-[2] -translate-x-1/2 text-slate-500 transition-colors hover:text-primary-600 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-500 dark:text-slate-400 dark:hover:text-primary-400 [@media(max-height:640px)]:hidden"
          aria-label="Scroll to experience"
        >
          <svg
            class="h-5 w-5"
            fill="none"
            viewBox="0 0 24 24"
            stroke-width="2"
            stroke="currentColor"
            aria-hidden="true"
          >
            <path stroke-linecap="round" stroke-linejoin="round" d="M19 14l-7 7m0 0l-7-7m7 7V3" />
          </svg>
        </a>
      </section>

      <!-- API Error Banner -->
      <div v-if="portfolioStore.error" class="mx-auto max-w-7xl px-6 pt-6" role="alert">
        <div
          class="rounded-lg border border-amber-300/50 bg-amber-50 px-4 py-3 text-sm text-amber-900 dark:border-amber-500/20 dark:bg-amber-500/10 dark:text-amber-200"
        >
          Unable to load portfolio data. Showing static fallback content.
        </div>
      </div>

      <!-- Experience Section -->
      <section id="experience" class="bg-slate-50 py-16 md:py-20 dark:bg-surface-1">
        <div class="mx-auto max-w-7xl px-6 sm:px-8 lg:px-12">
          <header class="mb-6 md:mb-8">
            <h2 class="section-title text-title font-semibold text-slate-900 dark:text-white">
              Experience
            </h2>
          </header>

          <div class="experience-list grid gap-6 sm:grid-cols-2 xl:grid-cols-3">
            <!-- Dynamic content from backend or static fallback.
                 Hierarchy swapped — the hiring-relevant role
                 title leads at full weight, the company name supports.
                 Logo chips are normalized 56px squares (wordmarks used to
                 balloon to 128px tiles); description clamps at 3 lines so
                 card bottoms align. Pre-2020 roles collapse into the
                 compact 'Earlier' list below the grid. -->
            <template v-if="companies.length">
              <article
                v-for="company in recentCompanies"
                :key="company.id"
                class="experience-card group relative flex flex-col rounded-2xl border border-slate-200 bg-white p-6 transition-colors hover:border-primary-400/60 hover:shadow-md dark:border-slate-800 dark:bg-surface-2 dark:hover:border-primary-400/40 dark:hover:bg-surface-3"
              >
                <header class="flex items-start gap-4">
                  <img
                    v-if="company.logo_url"
                    :src="safeUrl(company.logo_url)"
                    alt=""
                    class="card-logo h-14 w-14 shrink-0 rounded-lg bg-white object-contain p-2 ring-1 ring-slate-200 dark:bg-slate-100 dark:ring-slate-600"
                    width="56"
                    height="56"
                    loading="lazy"
                  />
                  <div class="min-w-0 flex-1">
                    <h3
                      class="job-title text-balance text-base font-semibold leading-snug text-slate-900 dark:text-white"
                    >
                      {{ company.title }}
                    </h3>
                    <p class="company-name mt-1 text-sm text-slate-500 dark:text-slate-400">
                      {{ company.name }}
                    </p>
                  </div>
                </header>
                <p
                  class="company-dates mt-4 font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400"
                >
                  {{ formatDate(company.start_date) }} —
                  {{ company.end_date ? formatDate(company.end_date) : 'Present' }}
                  <template v-if="company.location"> &middot; {{ company.location }}</template>
                </p>
                <p
                  class="company-description mt-3 line-clamp-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300"
                >
                  {{ company.description }}
                </p>

                <router-link
                  :to="{ name: 'experience-detail', params: { id: company.id } }"
                  class="mt-auto inline-flex items-center gap-1 pt-8 text-sm font-medium text-primary-600 transition-all after:absolute after:inset-0 hover:gap-2 hover:text-primary-700 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-500 dark:text-primary-400 dark:hover:text-primary-300"
                >
                  <!-- sr-only suffix: distinct link text per card, for screen
                       readers and the Lighthouse link-text audit alike -->
                  Learn more<span class="sr-only"> about {{ company.name }}</span>
                  <svg
                    class="h-3.5 w-3.5"
                    fill="none"
                    viewBox="0 0 24 24"
                    stroke-width="2"
                    stroke="currentColor"
                    aria-hidden="true"
                  >
                    <path
                      stroke-linecap="round"
                      stroke-linejoin="round"
                      d="M17 8l4 4m0 0l-4 4m4-4H3"
                    />
                  </svg>
                </router-link>
              </article>
            </template>
            <template v-else>
              <!-- Static fallback — rendered when the SSG build fetched no
                   companies from the backend. Kept in sync with seed_data;
                   update both when roles change. -->
              <article
                class="experience-card flex flex-col rounded-2xl border border-slate-200 bg-white p-6 transition-colors hover:border-primary-400/60 hover:shadow-md dark:border-slate-800 dark:bg-surface-2 dark:hover:border-primary-400/40 dark:hover:bg-surface-3"
              >
                <header>
                  <h3
                    class="job-title text-balance text-base font-semibold leading-snug text-slate-900 dark:text-white"
                  >
                    QA/RA &amp; Security Specialist
                  </h3>
                  <p class="company-name mt-1 text-sm text-slate-500 dark:text-slate-400">
                    Hermes Medical Solutions
                  </p>
                </header>
                <p
                  class="company-dates mt-4 font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400"
                >
                  May 2024 — Present &middot; Stockholm, Sweden
                </p>
                <p
                  class="company-description mt-3 line-clamp-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300"
                >
                  Product security for regulated medical software: threat modeling, FDA premarket
                  security documentation, IEC 81001-5-1 secure-lifecycle work, SBOM and
                  vulnerability management — alongside QA/RA work on V&amp;V and regulatory
                  submissions.
                </p>
              </article>
              <article
                class="experience-card flex flex-col rounded-2xl border border-slate-200 bg-white p-6 transition-colors hover:border-primary-400/60 hover:shadow-md dark:border-slate-800 dark:bg-surface-2 dark:hover:border-primary-400/40 dark:hover:bg-surface-3"
              >
                <header>
                  <h3
                    class="job-title text-balance text-base font-semibold leading-snug text-slate-900 dark:text-white"
                  >
                    Incident Support Specialist, Nordics
                  </h3>
                  <p class="company-name mt-1 text-sm text-slate-500 dark:text-slate-400">
                    Philips Healthcare
                  </p>
                </header>
                <p
                  class="company-dates mt-4 font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400"
                >
                  Mar 2022 — May 2024 &middot; Stockholm, Sweden
                </p>
                <p
                  class="company-description mt-3 line-clamp-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300"
                >
                  <!-- Mirrors the description stored on this companies row. The
                       product names are spelled IntelliSpace. -->
                  Level 1 support for IntelliSpace Portal and IntelliSpace Cardiovascular across the
                  Nordics and UK/Ireland — full incident lifecycle, upgrade assessment, and
                  cross-regional knowledge sharing for enterprise imaging informatics.
                </p>
              </article>
              <article
                class="experience-card flex flex-col rounded-2xl border border-slate-200 bg-white p-6 transition-colors hover:border-primary-400/60 hover:shadow-md dark:border-slate-800 dark:bg-surface-2 dark:hover:border-primary-400/40 dark:hover:bg-surface-3"
              >
                <header>
                  <h3
                    class="job-title text-balance text-base font-semibold leading-snug text-slate-900 dark:text-white"
                  >
                    Biomedical Engineer, Medical Imaging and Physiology
                  </h3>
                  <p class="company-name mt-1 text-sm text-slate-500 dark:text-slate-400">
                    Karolinska University Hospital
                  </p>
                </header>
                <p
                  class="company-dates mt-4 font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400"
                >
                  Jun 2021 — Dec 2021 &middot; Stockholm, Sweden
                </p>
                <p
                  class="company-description mt-3 line-clamp-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300"
                >
                  First-line support for one of Europe's largest imaging-equipment fleets: RIS/PACS
                  incident management, DICOM/HL7 integration work, and multi-vendor coordination
                  across GE, Philips, and Siemens systems.
                </p>
              </article>
            </template>
          </div>

          <!-- Pre-2020 roles as a compact list — eight equal
               cards gave summer jobs the same billing as the flagship
               role. Every entry keeps a real link to its detail page, so
               nothing falls out of the crawl. -->
          <div v-if="earlierCompanies.length" class="mt-10">
            <h3
              class="font-mono text-xs uppercase tracking-[0.2em] text-slate-500 dark:text-slate-400"
            >
              Earlier
            </h3>
            <ul
              class="mt-3 divide-y divide-slate-200 rounded-2xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-surface-2"
            >
              <li v-for="company in earlierCompanies" :key="company.id">
                <router-link
                  :to="{ name: 'experience-detail', params: { id: company.id } }"
                  class="group flex items-center gap-4 px-5 py-3.5 transition-colors first:rounded-t-2xl last:rounded-b-2xl hover:bg-slate-50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary-500 dark:hover:bg-surface-3"
                >
                  <img
                    v-if="company.logo_url"
                    :src="safeUrl(company.logo_url)"
                    alt=""
                    class="h-9 w-9 shrink-0 rounded-md bg-white object-contain p-1 ring-1 ring-slate-200 dark:bg-slate-100 dark:ring-slate-600"
                    width="36"
                    height="36"
                    loading="lazy"
                  />
                  <span class="flex min-w-0 flex-1 flex-col sm:flex-row sm:items-baseline sm:gap-2">
                    <span class="truncate text-sm font-medium text-slate-900 dark:text-white">
                      {{ company.title }}
                    </span>
                    <span class="truncate text-sm text-slate-500 dark:text-slate-400">
                      {{ company.name }}
                    </span>
                  </span>
                  <span class="shrink-0 font-mono text-xs text-slate-500 dark:text-slate-400">
                    {{ yearRange(company) }}
                  </span>
                  <svg
                    class="h-3.5 w-3.5 shrink-0 text-slate-400 transition-transform group-hover:translate-x-0.5 dark:text-slate-500"
                    fill="none"
                    viewBox="0 0 24 24"
                    stroke-width="2"
                    stroke="currentColor"
                    aria-hidden="true"
                  >
                    <path
                      stroke-linecap="round"
                      stroke-linejoin="round"
                      d="M17 8l4 4m0 0l-4 4m4-4H3"
                    />
                  </svg>
                </router-link>
              </li>
            </ul>
          </div>
        </div>
      </section>

      <!-- Education Section -->
      <section id="education" class="bg-white py-16 md:py-20 dark:bg-slate-950">
        <div class="mx-auto max-w-7xl px-6 sm:px-8 lg:px-12">
          <header class="mb-6 md:mb-8">
            <h2 class="section-title text-title font-semibold text-slate-900 dark:text-white">
              Education
            </h2>
          </header>

          <div class="education-grid grid gap-6 sm:grid-cols-2 xl:grid-cols-3">
            <template v-if="education.length">
              <article
                v-for="edu in education"
                :key="edu.id"
                class="education-card group flex flex-col rounded-2xl border border-slate-200 bg-white p-6 transition-colors hover:border-primary-400/60 hover:shadow-md dark:border-slate-800 dark:bg-surface-1 dark:hover:border-primary-400/40 dark:hover:bg-surface-2"
              >
                <header class="flex items-start gap-4">
                  <img
                    v-if="edu.logo_url"
                    :src="safeUrl(edu.logo_url)"
                    alt=""
                    class="card-logo h-14 w-14 shrink-0 rounded-lg bg-white object-contain p-2 ring-1 ring-slate-200 dark:bg-slate-100 dark:ring-slate-600"
                    width="56"
                    height="56"
                    loading="lazy"
                  />
                  <div class="min-w-0 flex-1">
                    <h3
                      class="education-institution text-lg font-semibold text-slate-900 dark:text-white"
                    >
                      {{ edu.institution }}
                    </h3>
                    <p
                      class="education-dates mt-1 font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400"
                    >
                      <!-- start_date is when the certification was EARNED,
                           end_date when it EXPIRES. Rendering end_date alone
                           printed "Jan 2029" on a credential awarded in
                           January 2026 — an unlabelled future year sitting
                           in the slot where every other card shows a range,
                           so it read as the award date and disagreed with
                           both the CV and the GitHub profile. The CV export
                           had already fixed this (api/v1/cv.py); the public
                           page had not. Labelled, because a bare range on a
                           certification reads as a period of study. -->
                      <template v-if="edu.is_certification && edu.end_date">
                        Issued {{ formatDate(edu.start_date) }} &middot; valid to
                        {{ formatDate(edu.end_date) }}
                      </template>
                      <template v-else>
                        {{ formatDate(edu.start_date) }} —
                        {{ edu.end_date ? formatDate(edu.end_date) : 'Present' }}
                      </template>
                    </p>
                  </div>
                </header>
                <p
                  class="education-degree mt-5 text-balance text-sm font-medium text-slate-900 dark:text-slate-100"
                >
                  {{ edu.degree }}
                </p>
                <p
                  v-if="edu.field_of_study"
                  class="education-field mt-0.5 text-sm text-slate-500 dark:text-slate-400"
                >
                  {{ edu.field_of_study }}
                </p>
                <p
                  v-if="edu.description"
                  class="education-description mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300"
                >
                  {{ edu.description }}
                </p>
                <a
                  v-if="edu.certificate_url"
                  :href="safeUrl(edu.certificate_url)"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="certificate-link mt-auto pt-8 inline-flex items-center gap-1 text-sm font-medium text-primary-600 transition-all hover:gap-2 hover:text-primary-700 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-500 dark:text-primary-400 dark:hover:text-primary-300"
                  :aria-label="`View certificate for ${edu.degree} from ${edu.institution} (opens in new tab)`"
                >
                  View certificate
                  <svg
                    class="external-icon h-3.5 w-3.5"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    aria-hidden="true"
                  >
                    <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
                    <polyline points="15 3 21 3 21 9" />
                    <line x1="10" y1="14" x2="21" y2="3" />
                  </svg>
                </a>
              </article>
            </template>
            <template v-else>
              <!-- Static fallback — rendered when the SSG build fetched no
                   education rows. It mirrors the education rows in the
                   database, which seed_data.py carries as well;
                   tests/unit/views/HomeFallbackParity.spec.ts checks the
                   fallback's text values against seed_data.py. -->
              <article
                class="education-card flex flex-col rounded-2xl border border-slate-200 bg-white p-6 transition-colors hover:border-primary-400/60 hover:shadow-md dark:border-slate-800 dark:bg-surface-1 dark:hover:border-primary-400/40 dark:hover:bg-surface-2"
              >
                <header>
                  <h3
                    class="education-institution text-lg font-semibold text-slate-900 dark:text-white"
                  >
                    CompTIA
                  </h3>
                  <p
                    class="education-dates mt-1 font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400"
                  >
                    Issued Jan 2026 &middot; valid to Jan 2029
                  </p>
                </header>
                <p
                  class="education-degree mt-5 text-balance text-sm font-medium text-slate-900 dark:text-slate-100"
                >
                  Security+
                </p>
                <p class="education-field mt-0.5 text-sm text-slate-500 dark:text-slate-400">
                  Cybersecurity
                </p>
                <p
                  class="education-description mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300"
                >
                  Industry-standard certification covering network security, threats,
                  vulnerabilities, and risk management.
                </p>
                <a
                  href="https://www.credly.com/badges/450d4dcd-e24c-4906-98b9-2ebb792f9462/public_url"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="certificate-link mt-auto pt-8 inline-flex items-center gap-1 text-sm font-medium text-primary-600 transition-all hover:gap-2 hover:text-primary-700 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-500 dark:text-primary-400 dark:hover:text-primary-300"
                  aria-label="View certificate for Security+ from CompTIA (opens in new tab)"
                >
                  View certificate
                  <svg
                    class="external-icon h-3.5 w-3.5"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    aria-hidden="true"
                  >
                    <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
                    <polyline points="15 3 21 3 21 9" />
                    <line x1="10" y1="14" x2="21" y2="3" />
                  </svg>
                </a>
              </article>
              <article
                class="education-card flex flex-col rounded-2xl border border-slate-200 bg-white p-6 transition-colors hover:border-primary-400/60 hover:shadow-md dark:border-slate-800 dark:bg-surface-1 dark:hover:border-primary-400/40 dark:hover:bg-surface-2"
              >
                <header>
                  <h3
                    class="education-institution text-lg font-semibold text-slate-900 dark:text-white"
                  >
                    Företagsuniversitetet
                  </h3>
                  <p
                    class="education-dates mt-1 font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400"
                  >
                    Aug 2026 — Dec 2026
                  </p>
                </header>
                <p
                  class="education-degree mt-5 text-balance text-sm font-medium text-slate-900 dark:text-slate-100"
                >
                  Management and Coordination of Information and Cyber Security (Course)
                </p>
                <p class="education-field mt-0.5 text-sm text-slate-500 dark:text-slate-400">
                  Information and Cyber Security
                </p>
                <p
                  class="education-description mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300"
                >
                  Sixteen-week YH course at half pace (40 YH credits) in leading and coordinating
                  information and cyber security, in two parts: Governance, Risk &amp; Compliance
                  (an information security management system built on the ISO 27000 series, NIST and
                  CIS Controls, with classification, risk analysis, continuity and supply-chain
                  security) and Cybersecurity (threat actors and the cyber kill chain, vulnerability
                  handling with CVSS, from log analysis to threat hunting, and IT forensics).
                </p>
                <a
                  href="https://foretagsuniversitetet-yh.trueoriginal.com/utbildningsbevis-226768-datacourse-select-title-4437/?lang=en"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="certificate-link mt-auto pt-8 inline-flex items-center gap-1 text-sm font-medium text-primary-600 transition-all hover:gap-2 hover:text-primary-700 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-500 dark:text-primary-400 dark:hover:text-primary-300"
                  aria-label="View certificate for Management and Coordination of Information and Cyber Security (Course) from Företagsuniversitetet (opens in new tab)"
                >
                  View certificate
                  <svg
                    class="external-icon h-3.5 w-3.5"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    aria-hidden="true"
                  >
                    <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
                    <polyline points="15 3 21 3 21 9" />
                    <line x1="10" y1="14" x2="21" y2="3" />
                  </svg>
                </a>
              </article>
              <article
                class="education-card flex flex-col rounded-2xl border border-slate-200 bg-white p-6 transition-colors hover:border-primary-400/60 hover:shadow-md dark:border-slate-800 dark:bg-surface-1 dark:hover:border-primary-400/40 dark:hover:bg-surface-2"
              >
                <header>
                  <h3
                    class="education-institution text-lg font-semibold text-slate-900 dark:text-white"
                  >
                    Företagsuniversitetet
                  </h3>
                  <p
                    class="education-dates mt-1 font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400"
                  >
                    Oct 2024 — Dec 2024
                  </p>
                </header>
                <p
                  class="education-degree mt-5 text-balance text-sm font-medium text-slate-900 dark:text-slate-100"
                >
                  Cybersecurity Fundamentals (Course)
                </p>
                <p class="education-field mt-0.5 text-sm text-slate-500 dark:text-slate-400">
                  Information Security
                </p>
                <p
                  class="education-description mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300"
                >
                  Eight-week YH course covering the threat landscape and cyber kill chain,
                  systematic information security work, incident response and digital forensics,
                  SCADA/ICS security, and secure software development.
                </p>
                <a
                  href="https://foretagsuniversitetet-yh.trueoriginal.com/utbildningsbevis-226768-datacourse-select-title-4436/?ref=linkedin-profile&amp;lang=en"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="certificate-link mt-auto pt-8 inline-flex items-center gap-1 text-sm font-medium text-primary-600 transition-all hover:gap-2 hover:text-primary-700 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-500 dark:text-primary-400 dark:hover:text-primary-300"
                  aria-label="View certificate for Cybersecurity Fundamentals (Course) from Företagsuniversitetet (opens in new tab)"
                >
                  View certificate
                  <svg
                    class="external-icon h-3.5 w-3.5"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2"
                    aria-hidden="true"
                  >
                    <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />
                    <polyline points="15 3 21 3 21 9" />
                    <line x1="10" y1="14" x2="21" y2="3" />
                  </svg>
                </a>
              </article>
              <article
                class="education-card flex flex-col rounded-2xl border border-slate-200 bg-white p-6 transition-colors hover:border-primary-400/60 hover:shadow-md dark:border-slate-800 dark:bg-surface-1 dark:hover:border-primary-400/40 dark:hover:bg-surface-2"
              >
                <header>
                  <h3
                    class="education-institution text-lg font-semibold text-slate-900 dark:text-white"
                  >
                    KTH Royal Institute of Technology
                  </h3>
                  <p
                    class="education-dates mt-1 font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400"
                  >
                    Aug 2018 — Jun 2021
                  </p>
                </header>
                <p
                  class="education-degree mt-5 text-balance text-sm font-medium text-slate-900 dark:text-slate-100"
                >
                  Master of Science
                </p>
                <p class="education-field mt-0.5 text-sm text-slate-500 dark:text-slate-400">
                  Biomedical Engineering &ndash; Computer Science
                </p>
                <p
                  class="education-description mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300"
                >
                  Master's Thesis — 'Improving Quality Assurance of Radiology Equipment Using
                  Process Modelling and Multi-actor System Analysis'
                </p>
              </article>
              <article
                class="education-card flex flex-col rounded-2xl border border-slate-200 bg-white p-6 transition-colors hover:border-primary-400/60 hover:shadow-md dark:border-slate-800 dark:bg-surface-1 dark:hover:border-primary-400/40 dark:hover:bg-surface-2"
              >
                <header>
                  <h3
                    class="education-institution text-lg font-semibold text-slate-900 dark:text-white"
                  >
                    Lund University
                  </h3>
                  <p
                    class="education-dates mt-1 font-mono text-xs uppercase tracking-wider text-slate-500 dark:text-slate-400"
                  >
                    Aug 2015 — Jun 2018
                  </p>
                </header>
                <p
                  class="education-degree mt-5 text-balance text-sm font-medium text-slate-900 dark:text-slate-100"
                >
                  Bachelor of Science
                </p>
                <p class="education-field mt-0.5 text-sm text-slate-500 dark:text-slate-400">
                  Biomedical Engineering
                </p>
                <p
                  class="education-description mt-3 text-sm leading-relaxed text-slate-600 dark:text-slate-300"
                >
                  Bachelor's Thesis — 'Development of a User-friendly Method of Processing Data from
                  Ergonomics Measurements Utilizing Inclinometers'
                </p>
              </article>
            </template>
          </div>
        </div>
      </section>

      <!-- Publications/Research Section -->
      <section id="publications" class="bg-slate-50 py-16 md:py-20 dark:bg-surface-1">
        <div class="mx-auto max-w-7xl px-6 sm:px-8 lg:px-12">
          <header class="mb-6 md:mb-8">
            <h2 class="section-title text-title font-semibold text-slate-900 dark:text-white">
              Research &amp; Publications
            </h2>
          </header>
          <div
            v-if="documentsLoading"
            class="rounded-2xl border border-dashed border-slate-200 px-6 py-12 text-center text-sm text-slate-500 dark:border-slate-800 dark:text-slate-400"
            role="status"
            aria-live="polite"
          >
            Loading publications...
          </div>
          <div
            v-else-if="documents.length"
            class="documents-grid grid gap-6 sm:grid-cols-2 xl:grid-cols-3"
          >
            <DocumentCard v-for="document in documents" :key="document.id" :document="document" />
          </div>
          <!-- Quiet degradation: documents are baked at SSG time,
               so this renders only when the bake AND the client refetch both
               failed — a one-line note, not a raw axios string in a red wall. -->
          <p v-else class="text-sm text-slate-500 dark:text-slate-400">
            Publications are unavailable right now.
          </p>
        </div>
      </section>

      <!-- Projects Section -->
      <section id="projects" class="bg-white py-16 md:py-20 dark:bg-slate-950">
        <div class="mx-auto max-w-7xl px-6 sm:px-8 lg:px-12">
          <header class="mb-6 md:mb-8">
            <h2 class="section-title text-title font-semibold text-slate-900 dark:text-white">
              Security Tooling &amp; Projects
            </h2>
          </header>

          <!-- Curated projects, PRERENDERED. These come from the database
               via the store, so vite-ssg bakes them into the HTML: they are
               present for crawlers, for readers without JS, and before any
               scroll. The GitHubStats block below is client-only AND gated
               behind an IntersectionObserver, so without this grid the
               section would prerender as a heading with nothing under it.
               The curated copy is shown instead of the GitHub API's repo
               blurbs, and the backend allowlist (PUBLIC_REPO_ALLOWLIST)
               governs what the live cards may show. -->
          <div
            v-if="featuredProjects.length"
            class="projects-grid grid gap-6 sm:grid-cols-2 lg:grid-cols-3"
          >
            <ProjectCard v-for="project in featuredProjects" :key="project.id" :project="project" />
          </div>

          <!-- GitHub Stats with Featured Projects — progressive enhancement
               layered on top of the prerendered cards above, never the sole
               source of this section's content. -->
          <GitHubStats
            username="Dashtid"
            :exclude="featuredProjects.map(p => p.name)"
            :class="featuredProjects.length ? 'mt-10' : ''"
            @loaded="projectCardAnimation.refresh()"
          />
        </div>
      </section>

      <!-- Open Source Section: merged upstream PRs from the
           public OSS endpoint — third-party-verifiable evidence. Every
           link goes to the upstream PR itself. Renders nothing when the
           fetch fails (optional evidence, not core content). -->
      <section
        v-if="ossContributions.length"
        id="oss"
        class="bg-slate-50 py-16 md:py-20 dark:bg-surface-1"
      >
        <div class="mx-auto max-w-7xl px-6 sm:px-8 lg:px-12">
          <header class="mb-6 md:mb-8">
            <h2 class="section-title text-title font-semibold text-slate-900 dark:text-white">
              Open-Source Security Contributions
            </h2>
            <p class="mt-3 max-w-2xl text-slate-600 dark:text-slate-300">
              Merged upstream pull requests in open-source security tools: SBOM generation and
              vulnerability matching (Syft, Grype and their container-image library, Stereoscope),
              DefectDojo report parsers and AWS IAM trust graphs (Cartography). Also merged: pull
              requests to other open-source libraries. Each entry links to the pull request itself.
            </p>
          </header>

          <ul
            class="oss-list divide-y divide-slate-200 rounded-2xl border border-slate-200 bg-white dark:divide-slate-800 dark:border-slate-800 dark:bg-surface-2"
          >
            <li v-for="pr in ossContributions" :key="`${pr.repoNameWithOwner}#${pr.number}`">
              <a
                :href="safeUrl(pr.url)"
                target="_blank"
                rel="noopener noreferrer"
                class="group flex items-start gap-4 px-5 py-4 transition-colors first:rounded-t-2xl last:rounded-b-2xl hover:bg-slate-50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary-500 dark:hover:bg-surface-3"
                @click="trackOutbound('oss', pr.repoNameWithOwner)"
              >
                <span class="min-w-0 flex-1">
                  <span class="font-mono text-xs text-slate-500 dark:text-slate-400">
                    {{ pr.repoNameWithOwner }}#{{ pr.number }}
                  </span>
                  <span
                    class="mt-0.5 block font-medium text-slate-900 group-hover:text-primary-700 dark:text-white dark:group-hover:text-primary-300"
                  >
                    {{ pr.title }}
                  </span>
                  <span
                    v-if="ossBlurb(pr)"
                    class="mt-1 block text-sm leading-relaxed text-slate-600 dark:text-slate-300"
                  >
                    {{ ossBlurb(pr) }}
                  </span>
                  <!-- sr-only, NOT aria-label: a label would suppress the
                       composed repo/number/title/blurb accessible name -->
                  <span class="sr-only"> (opens in new tab)</span>
                </span>
                <span
                  class="flex shrink-0 items-center gap-2 font-mono text-xs text-slate-500 dark:text-slate-400"
                >
                  {{ formatDate(pr.mergedAt) }}
                  <svg
                    class="h-3.5 w-3.5 text-slate-400 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 dark:text-slate-500"
                    fill="none"
                    viewBox="0 0 24 24"
                    stroke-width="2"
                    stroke="currentColor"
                    aria-hidden="true"
                  >
                    <path
                      stroke-linecap="round"
                      stroke-linejoin="round"
                      d="M13.5 6H5.25A2.25 2.25 0 003 8.25v10.5A2.25 2.25 0 005.25 21h10.5A2.25 2.25 0 0018 18.75V10.5m-10.5 6L21 3m0 0h-5.25M21 3v5.25"
                    />
                  </svg>
                </span>
              </a>
            </li>
          </ul>
        </div>
      </section>

      <!-- About Section -->
      <section id="about" class="bg-white py-16 md:py-20 dark:bg-slate-950">
        <div class="mx-auto max-w-7xl px-6 sm:px-8 lg:px-12">
          <header class="mb-6 md:mb-8">
            <h2 class="section-title text-title font-semibold text-slate-900 dark:text-white">
              About Me
            </h2>
          </header>

          <div class="about-layout grid max-w-6xl items-start gap-10 lg:grid-cols-[280px_1fr]">
            <div class="about-block">
              <picture>
                <!-- NO AVIF source, deliberately. An <source type="image/avif">
                     listed first only pays off if the AVIF is SMALLER, and for
                     this portrait it never was: the shipped pair was 138 KB
                     AVIF vs 100 KB WebP, so every AVIF-capable browser (~95% of
                     traffic) was served 37% MORE bytes than the format it was
                     preempting. Re-encoding confirmed it is the image, not the
                     old encoder — a second encoder put AVIF above WebP at every
                     quality, and even at q=60 (visibly degraded) AVIF only
                     matched WebP at q=82. Do not re-add an AVIF source without
                     measuring both files first.

                     Both assets are now 560px wide, not 851px: the element
                     renders in a 280px grid column, so 560px is exactly 2x DPR
                     and the old 851px master was ~3x oversized at 1x. PNG
                     fallback stays a 192-colour palette PNG for the <3% of
                     clients with no WebP support. -->
                <source srcset="/images/optimized/cropped.webp" type="image/webp" />
                <img
                  src="/images/optimized/cropped.png"
                  alt="Portrait of David Dashti"
                  class="mx-auto h-auto w-[260px] rounded-2xl object-cover ring-1 ring-slate-200 lg:mx-0 lg:w-full dark:ring-slate-800"
                  width="280"
                  height="326"
                  loading="lazy"
                />
              </picture>
            </div>
            <div class="about-block max-w-[65ch] text-slate-600 dark:text-slate-300">
              <p
                class="text-balance text-lg font-medium leading-relaxed text-slate-800 dark:text-slate-100"
              >
                Product and application security for regulated medical software. I write the
                cybersecurity documentation that a medical device has to bring to a regulator.
              </p>
              <p class="mt-5 leading-relaxed">
                I'm a QA/RA &amp; Security Specialist at Hermes Medical Solutions, where I author
                the product cybersecurity evidence that goes into regulatory submissions — threat
                models, security risk assessments and the premarket security documentation itself —
                inside an ISO 13485 quality system, against IEC 81001-5-1 and FDA premarket
                cybersecurity requirements (FD&amp;C Act section 524B). The role also covers EU AI
                Act readiness.
              </p>
              <div class="mt-6">
                <p
                  class="font-mono text-xs uppercase tracking-[0.2em] text-slate-500 dark:text-slate-400"
                >
                  Current focus areas
                </p>
                <ul class="mt-4 space-y-3">
                  <li class="flex gap-3 leading-relaxed">
                    <span
                      class="mt-2.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-500"
                      aria-hidden="true"
                    ></span>
                    Premarket cybersecurity for medical software (FDA 524B, IEC 81001-5-1)
                  </li>
                  <li class="flex gap-3 leading-relaxed">
                    <span
                      class="mt-2.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-500"
                      aria-hidden="true"
                    ></span>
                    Security risk management and threat modeling across the product lifecycle
                  </li>
                  <li class="flex gap-3 leading-relaxed">
                    <span
                      class="mt-2.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-500"
                      aria-hidden="true"
                    ></span>
                    Supporting market clearance for medical devices (FDA 510(k), EU MDR)
                  </li>
                  <li class="flex gap-3 leading-relaxed">
                    <span
                      class="mt-2.5 h-1.5 w-1.5 shrink-0 rounded-full bg-primary-500"
                      aria-hidden="true"
                    ></span>
                    Application security — secure SDLC, SAST/SCA and CI/CD hardening for regulated
                    software
                  </li>
                </ul>
              </div>
              <div class="mt-6">
                <p
                  class="font-mono text-xs uppercase tracking-[0.2em] text-slate-500 dark:text-slate-400"
                >
                  Technical skills
                </p>
                <p class="mt-4 leading-relaxed">
                  Windows Server, Unix/Linux, Docker, Kubernetes, PowerShell, Bash, Python and Git
                </p>
              </div>
              <p class="mt-6 leading-relaxed">
                I care about making healthcare technology safer and more trustworthy — protecting
                patients by making sure the software inside their care is secure by design.
              </p>
              <!-- The site as its own work sample. Every claim here is checkable in
                   the repo README: script-src 'self' CSP, a post-deploy smoke test
                   that asserts the production security headers, SHA-pinned actions
                   and checksum-verified scanning. Keep the wording tied to what the
                   README actually documents. -->
              <p
                class="mt-6 border-t border-slate-200 pt-6 text-sm leading-relaxed dark:border-slate-800"
              >
                This site is itself a work sample — its content-security policy, CI gates and
                supply-chain posture are documented in
                <a
                  href="https://github.com/Dashtid/portfolio-site"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="underline decoration-slate-300 underline-offset-4 transition-colors hover:text-primary-600 hover:decoration-primary-400 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-500 dark:decoration-slate-600 dark:hover:text-primary-400"
                  aria-label="Portfolio site source repository on GitHub (opens in new tab)"
                  @click="trackOutbound('github', 'about-security-posture')"
                >
                  the repository</a
                >.
              </p>
            </div>
          </div>
        </div>
      </section>

      <!-- Words block: latest writing, filippo.io-style. Renders only when
           writingPosts has entries, and none are published (content/writing
           holds only its README). This band is bg-white, like About above it
           and the footer below, so the band colours around About assume the
           section is absent. -->
      <section
        v-if="writingPosts.length"
        id="writing-latest"
        class="bg-white py-16 md:py-20 dark:bg-slate-950"
      >
        <div class="mx-auto max-w-7xl px-6 sm:px-8 lg:px-12">
          <header class="mb-6 md:mb-8">
            <h2 class="section-title text-title font-semibold text-slate-900 dark:text-white">
              Writing
            </h2>
          </header>
          <ul class="max-w-2xl space-y-4">
            <li v-for="post in writingPosts.slice(0, 3)" :key="post.slug">
              <router-link
                :to="`/writing/${post.slug}`"
                class="group flex items-baseline justify-between gap-6 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-500"
              >
                <span
                  class="font-medium text-slate-900 group-hover:text-primary-700 dark:text-white dark:group-hover:text-primary-300"
                >
                  {{ post.title }}
                </span>
                <span class="shrink-0 font-mono text-xs text-slate-500 dark:text-slate-400">
                  {{ formatDate(post.date) }}
                </span>
              </router-link>
            </li>
          </ul>
          <router-link
            to="/writing"
            class="mt-6 inline-flex items-center gap-1 text-sm font-medium text-primary-600 transition-all hover:gap-2 hover:text-primary-700 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-primary-500 dark:text-primary-400 dark:hover:text-primary-300"
          >
            All writing
          </router-link>
        </div>
      </section>
    </main>

    <!-- Footer Section -->
    <FooterSection />

    <!-- Back to Top Button -->
    <BackToTop />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onServerPrefetch, nextTick, ref, watch } from 'vue'
import { usePortfolioStore } from '../stores/portfolio'
import type { Company } from '../types'
import NavBar from '../components/NavBar.vue'
import FooterSection from '../components/FooterSection.vue'
import BackToTop from '../components/BackToTop.vue'
import DocumentCard from '../components/DocumentCard.vue'
import GitHubStats from '../components/GitHubStats.vue'
import ProjectCard from '../components/ProjectCard.vue'
// The Canvas2D field is ~2KB and dependency-free, so it ships
// in the home chunk directly — no async-component/error-boundary
// scaffolding needed (that machinery existed for the 122KB three.js
// chunk this replaced). It renders a static frame under reduced motion,
// so the only gate left is the theme.
import CanvasHeroField from '../components/CanvasHeroField.vue'
import { useIntersectionAnimation } from '../composables/useIntersectionAnimation'
import { useHashAlignment } from '../composables/useHashAlignment'
import { useTheme } from '../composables/useTheme'
import { useOutboundTracking } from '../composables/useOutboundTracking'
import { safeUrl } from '../utils/safeUrl'
import { OSS_BLURBS } from '../data/ossBlurbs'
import { writingPosts } from '../data/writing'
import type { OssContribution } from '../types'

const { isDark } = useTheme()

// Flipped in onMounted below — see the CanvasHeroField comment in the
// template for why the canvas must not render during hydration.
const heroCanvasReady = ref(false)
const { trackOutbound } = useOutboundTracking()

// Hand-written one-liner per merged PR; missing blurb -> title only
const ossBlurb = (pr: OssContribution): string | undefined =>
  OSS_BLURBS[`${pr.repoNameWithOwner}#${pr.number}`]
import { useHead } from '@unhead/vue'
import { logger } from '../utils/logger'

useHead({
  title: 'David Dashti — Product & Application Security | Medical Devices',
  script: [
    {
      type: 'application/ld+json',
      // ProfilePage lives on the home route only — in the shared
      // index.html template it claimed every experience page WAS the profile
      // page, with dateModified frozen at 2026-04-09. Stamped at SSG time.
      innerHTML: JSON.stringify({
        '@context': 'https://schema.org',
        '@type': 'ProfilePage',
        '@id': 'https://dashti.se/#profilepage',
        name: 'David Dashti - Professional Profile',
        url: 'https://dashti.se',
        mainEntity: { '@id': 'https://dashti.se/#person' },
        dateModified: new Date().toISOString().slice(0, 10),
        isPartOf: { '@id': 'https://dashti.se/#website' }
      })
    }
  ],
  meta: [
    {
      name: 'description',
      content:
        'Medical device cybersecurity and application security in Stockholm: FDA 524B premarket documentation, threat modeling, SBOM and secure SDLC.'
    }
  ],
  link: [{ rel: 'canonical', href: 'https://dashti.se/' }]
})

const portfolioStore = usePortfolioStore()

// Fetch portfolio data during the SSG render so vite-ssg
// captures the populated Pinia state into __INITIAL_STATE__ and clients
// see hydrated content immediately. onServerPrefetch is awaited by the
// server renderer before the HTML is captured, and — unlike the previous
// top-level `await` — it keeps setup() compiled as a synchronous
// function.
//
// That distinction is load-bearing: an async setup() under App.vue's
// route <Transition> made Vue discard the entire prerendered DOM on
// every page load and re-render it client-side through the transition
// (a full leave/enter cycle at startup). With a populated
// __INITIAL_STATE__ the swap was near-atomic; with an empty one (SSG
// build couldn't reach the API, or e2e where the API is cross-origin)
// the page went blank until the refetch settled — seconds on slow
// machines, and the source of the CI-only `h1Count = 0` e2e failure.
//
// Failures here MUST NOT throw — a throw would fail the entire SSG
// build over a transient API blip. The static fallback content below
// carries the page when the API is unreachable.
//
// One retry after a short pause: build infrastructure (GitHub runners,
// Vercel) shares egress IPs and intermittently loses 1-4 of the parallel
// fetches against the API — a Vercel build shipped with education and
// skills baked empty while companies and projects succeeded. Since
// hydrated clients trust the baked payload, a partial bake would
// otherwise stick for every visitor until the next deploy.
onServerPrefetch(async () => {
  if (portfolioStore.companies.length === 0) {
    try {
      await portfolioStore.fetchAllData()
      if (portfolioStore.error) {
        await new Promise(resolve => setTimeout(resolve, 2000))
        await portfolioStore.fetchAllData()
      }
    } catch (error) {
      logger.error('Portfolio data fetch failed during SSG render:', error)
    }
  }
})

// Computed properties for education from API - sorted by end_date (newest first)
const education = computed(() => {
  const items = portfolioStore.education || []
  return [...items].sort((a, b) => {
    const dateA = a.end_date ? new Date(a.end_date).getTime() : Date.now()
    const dateB = b.end_date ? new Date(b.end_date).getTime() : Date.now()
    return dateB - dateA
  })
})

// Documents come from the store (baked into __INITIAL_STATE__ at SSG time);
// the skeleton shows only while a live fetch is actually pending
// with nothing baked to show.
const documents = computed(() => portfolioStore.documents || [])

// Curated, admin-managed projects — ordered as the CMS orders them, so the
// flagship leads. Baked at SSG time (see the Projects section comment).
const featuredProjects = computed(() =>
  [...(portfolioStore.featuredProjects || [])].sort(
    (a, b) => (a.order_index ?? 0) - (b.order_index ?? 0)
  )
)
const ossContributions = computed(() => portfolioStore.ossContributions || [])
const documentsLoading = computed(() => portfolioStore.loading && documents.value.length === 0)

// Computed properties
const companies = computed(() => portfolioStore.companies || [])
const companiesByDate = computed(() => {
  return [...companies.value].sort((a, b) => {
    if (!a.start_date) return 1
    if (!b.start_date) return -1
    return new Date(b.start_date).getTime() - new Date(a.start_date).getTime()
  })
})

// The grid shows the healthcare-era roles; pre-2020 stints
// (Scania summers, military service) collapse into the compact Earlier
// list so Hermes/Philips lead the section.
const EARLIER_CUTOFF = new Date('2020-01-01').getTime()
const recentCompanies = computed(() =>
  companiesByDate.value.filter(
    c => c.start_date && new Date(c.start_date).getTime() >= EARLIER_CUTOFF
  )
)
const earlierCompanies = computed(() =>
  companiesByDate.value.filter(
    c => !c.start_date || new Date(c.start_date).getTime() < EARLIER_CUTOFF
  )
)

// Compact year label for Earlier rows: "2016" or "2014–2015"
const yearRange = (company: Company): string => {
  if (!company.start_date) return ''
  // getUTCFullYear, not getFullYear: date-only strings parse as UTC
  // midnight, so local extraction rolls Jan-1 dates back a year for
  // every UTC-negative visitor (FDF 2014 would render 2013 in New York).
  const start = new Date(company.start_date).getUTCFullYear()
  if (Number.isNaN(start)) return ''
  const end = company.end_date ? new Date(company.end_date).getUTCFullYear() : start
  return start === end || Number.isNaN(end) ? String(start) : `${start}–${end}`
}

// Methods
const formatDate = (dateString: string | null | undefined): string => {
  if (!dateString) return ''
  const date = new Date(dateString)
  // timeZone UTC: date-only strings parse as UTC midnight, so local
  // formatting shifts them a day (and at month edges a month) backward
  // for UTC-negative visitors — and diverges from the UTC-baked SSG HTML.
  return date.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    timeZone: 'UTC'
  })
}

// IntersectionObserver-driven entrance animations replace the
// previous GSAP + ScrollTrigger pass. Stagger is now a per-element CSS
// transition-delay rather than a tween timeline; the animation itself
// is a CSS transition driven by the `[data-anim]` attribute (defined
// in the scoped <style> below). Drops ~45 KB gzipped of gsap from the
// home-page critical path.
//
// These MUST be called here in setup, not inside onMounted: the composable
// registers its own onMounted/onBeforeUnmount hooks, and after an await
// inside an onMounted callback Vue has no active instance to register
// against — the previous call site silently made every entrance animation
// dead code. Document cards render only after the fetch below resolves,
// so that batch is re-scanned via refresh() once the data is in the DOM.
useIntersectionAnimation('.experience-card', { stagger: 0.12 })
useIntersectionAnimation('.education-card', { stagger: 0.12 })
// Repo cards render only after GitHubStats' lazy fetch resolves —
// re-scanned via @loaded on the <GitHubStats> tag, like document cards.
const projectCardAnimation = useIntersectionAnimation('.project-card', { stagger: 0.12 })
const documentCardAnimation = useIntersectionAnimation('.document-card', { stagger: 0.12 })
useIntersectionAnimation('.section-title', { stagger: 0 })
useIntersectionAnimation('.about-block', { stagger: 0.12 })

// Cross-route hash landings (/experience/:id → /#publications) scroll while
// the page is still settling — late images/canvas above the target shift the
// layout after the router's scroll, leaving sections 10-60px off the navbar
// edge. This re-aligns once things go quiet (and yields to any user input).
useHashAlignment()

// Load data on mount. Portfolio data (documents included)
// normally arrives via __INITIAL_STATE__ (baked by the onServerPrefetch
// above); the fetch here is the client-side fallback for an empty
// hydration payload — it fills the store after mount without blocking
// hydration, so the prerendered DOM (and its static fallback content)
// stays on screen while it runs.
onMounted(() => {
  heroCanvasReady.value = true

  // Refetch when the baked payload looks incomplete — not just fully
  // empty. Build-time fetches fail per-collection (a live deploy shipped
  // education/skills empty next to populated companies/projects), and a
  // hydrated client trusts whatever was baked, so a partial bake would
  // otherwise stay partial for every visitor until the next deploy.
  const bakePartial =
    portfolioStore.error !== null ||
    portfolioStore.companies.length === 0 ||
    portfolioStore.skills.length === 0 ||
    portfolioStore.projects.length === 0 ||
    portfolioStore.education.length === 0 ||
    portfolioStore.documents.length === 0
  if (bakePartial) {
    Promise.resolve(portfolioStore.fetchAllData()).catch((error: unknown) => {
      logger.error('Portfolio data fetch failed after mount:', error)
    })
  } else if (portfolioStore.ossContributions.length === 0) {
    // OSS is deliberately OUTSIDE bakePartial (a failed optional fetch
    // must not trigger the full refetch or the fallback banner), but an
    // empty bake should still self-heal quietly — otherwise a build that
    // ran while the endpoint was down hides the strip until next deploy.
    void portfolioStore.fetchOssContributions()
  }
})

// Document cards render whenever the store fills (baked payload or the
// fallback refetch above) — hand the new elements to the observer then.
watch(
  () => documents.value.length,
  async () => {
    await nextTick()
    documentCardAnimation.refresh()
  }
)
</script>

<style scoped>
.portfolio-home {
  padding-top: 0;
}

/*
 * Entrance animations driven by useIntersectionAnimation.
 * `[data-anim="hidden"]` is set on mount; the observer flips elements
 * to `[data-anim="visible"]` as they scroll into view. Transitions are
 * GPU-friendly (transform + opacity only), so the same look the GSAP
 * pass produced — slide-up + fade — runs without the GSAP runtime.
 *
 * `:deep` because `scoped` doesn't rewrite the attribute selector
 * across element boundaries (the data attribute lives on cards rendered
 * by child components).
 */
/* Transition lives on [data-anim] (both states): CSS transitions run from
   the AFTER-change style, so a transition declared only on the hidden
   state makes the reveal snap. border/bg/color are included so cards
   whose transition-colors utility this rule overrides (scoped beats the
   utilities layer) keep their hover feedback. */
:deep([data-anim]) {
  transition:
    opacity 0.5s ease-out,
    transform 0.5s ease-out,
    box-shadow 0.2s ease,
    border-color 0.2s ease,
    background-color 0.2s ease,
    color 0.2s ease;
}

:deep([data-anim='hidden']) {
  opacity: 0;
  transform: translate3d(0, 30px, 0);
  will-change: opacity, transform;
}

/* Tabbing reaches a card before the IntersectionObserver has revealed it:
   the browser scrolls the link into view, then the fade runs for 0.5s plus
   up to 0.24s of stagger, and for that whole window the focused element and
   its focus ring are literally invisible (WCAG 2.4.7). Mouse users never hit
   it, so it survives normal QA. Focus wins over the reveal animation. */
:deep([data-anim='hidden']:focus-within) {
  opacity: 1;
  transform: none;
  transition: none;
}

:deep([data-anim='visible']) {
  opacity: 1;
  transform: translate3d(0, 0, 0);
  will-change: auto;
}

@media (prefers-reduced-motion: reduce) {
  :deep([data-anim]) {
    transition: none !important;
    transform: none !important;
  }
}

/* No html rule here: scoped selectors can't reach <html>, and the real
   (reduced-motion-aware) scroll-behavior lives in style.css @layer base. */

:deep(.navbar-custom) {
  z-index: 1000;
}

/* Light-mode signal trace. pathLength="1" on the SVG path
   normalizes the dash math so a 1-unit dash covers the whole trace; the
   draw runs once on load, and each gate node fades in as the trace
   reaches it (staggered by --node-i). Reduced motion: fully drawn. */
.trace-path {
  stroke-dasharray: 1;
  stroke-dashoffset: 1;
  animation: trace-draw 1.6s cubic-bezier(0.4, 0, 0.2, 1) 0.3s forwards;
}

.trace-node {
  opacity: 0;
  animation: trace-node-in 0.5s ease-out forwards;
  animation-delay: calc(0.45s + var(--node-i) * 0.28s);
}

/* The stagger index used to be an inline style="--node-i: n" on each <g>,
   which was the ONLY styled markup in the whole baked site and the sole
   reason style-src still carried 'unsafe-inline'. Source order is the
   animation order, so nth-of-type expresses the same fact without an
   attribute — and the CSP drops inline styles entirely. */
.trace-nodes > .trace-node:nth-of-type(1) {
  --node-i: 0;
}
.trace-nodes > .trace-node:nth-of-type(2) {
  --node-i: 1;
}
.trace-nodes > .trace-node:nth-of-type(3) {
  --node-i: 2;
}
.trace-nodes > .trace-node:nth-of-type(4) {
  --node-i: 3;
}
.trace-nodes > .trace-node:nth-of-type(5) {
  --node-i: 4;
}

.node-box {
  fill: #ffffff;
  stroke: var(--primary-500);
  stroke-width: 1.5;
}

.node-end {
  fill: var(--primary-500);
}

.node-label {
  font-family: var(--font-mono);
  font-size: 10px;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  fill: var(--color-slate-500);
}

@keyframes trace-draw {
  to {
    stroke-dashoffset: 0;
  }
}

@keyframes trace-node-in {
  to {
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .trace-path {
    animation: none;
    stroke-dashoffset: 0;
  }

  .trace-node {
    animation: none;
    opacity: 1;
  }
}
</style>
