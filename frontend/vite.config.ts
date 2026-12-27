import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import { VitePWA } from 'vite-plugin-pwa'
import path from 'path'
import os from 'os'
import fs from 'fs'
import { execFileSync } from 'child_process'
import { visualizer } from 'rollup-plugin-visualizer'
import { sentryVitePlugin } from '@sentry/vite-plugin'

// Sourcemap upload is gated on a build-time SENTRY_AUTH_TOKEN
// (passed via `vercel deploy --build-env` from the SENTRY_AUTH_TOKEN GitHub
// secret). Without it the plugin is absent and sourcemap stays off, so maps
// can never ship to the CDN unprotected: with the token, 'hidden' maps are
// generated, uploaded to Sentry, then deleted before deploy by
// filesToDeleteAfterUpload.
const SENTRY_UPLOAD_ENABLED = Boolean(process.env.SENTRY_AUTH_TOKEN)

// Token builds upload through the `sentry` CLI SDK, and that SDK reports its
// own errors and timings to Sentry by default. `telemetry: false` below
// reaches only the plugin; SENTRY_CLI_NO_TELEMETRY=1 turns the SDK's off.
if (SENTRY_UPLOAD_ENABLED) process.env.SENTRY_CLI_NO_TELEMETRY ??= '1'

// Footer build stamp: which commit is deployed and when the bundle was
// baked. VITE_APP_VERSION is the GITHUB_SHA the deploy job forwards into
// Vercel's build env; GITHUB_SHA covers Actions-built dists
// (e2e, lighthouse); local builds fall back to git. Empty means "no
// provenance available" and FooterSection hides the line entirely.
const BUILD_COMMIT = (() => {
  const fromEnv = process.env.VITE_APP_VERSION ?? process.env.GITHUB_SHA ?? ''
  if (/^[0-9a-f]{7,40}$/i.test(fromEnv)) return fromEnv.slice(0, 7).toLowerCase()
  try {
    return execFileSync('git', ['rev-parse', '--short=7', 'HEAD'], {
      cwd: import.meta.dirname,
      encoding: 'utf-8',
      stdio: ['ignore', 'pipe', 'ignore']
    }).trim()
  } catch {
    return ''
  }
})()

// https://vite.dev/config/
export default defineConfig({
  // Use temp directory to avoid OneDrive path issues with spaces
  cacheDir: path.join(os.tmpdir(), 'vite-cache-portfolio'),
  // vite-ssg reads `ssgOptions` from the resolved config (Object.assign of
  // config.ssgOptions then CLI args). onBeforePageRender gets the built
  // index.html once per route; onFinished runs once after every route is
  // prerendered.
  ssgOptions: {
    // Drop index.html's comments, which explain its tags to whoever edits it.
    // unhead 3 moves all head tags into one block at the end of <head>, so the
    // comments would come first and push <meta charset> out of the first 1024
    // bytes, where HTML wants it (invariant 9 in verify-dist-invariants.mjs).
    // The app's own markup goes in after this hook, so the comment nodes that
    // hydration needs are not touched.
    onBeforePageRender: (_route, html) =>
      html
        .split('<!--')
        .map((part, i) => (i === 0 ? part : part.slice(part.indexOf('-->') + '-->'.length)))
        .join(''),

    // Inject the experience detail pages into the sitemap. They're derived
    // from the actual prerendered output (dist/experience/*.html) — the same
    // route set includedRoutes builds from the live company list — so the
    // sitemap never drifts from what's deployed and no company UUID is
    // hardcoded. The static base (home + section anchors) lives in
    // public/sitemap.xml and is copied into dist before this hook runs.
    onFinished() {
      const distDir = path.resolve(import.meta.dirname, 'dist')

      // Convert vite-ssg's executable state script into a
      // non-executing JSON data block so script-src needs no per-build
      // hashes. The captured group is the double-encoded JSON string
      // literal serializeState emits (with <, >, / escaped, so a literal
      // </script> can never appear inside and the lazy match is safe);
      // it is kept verbatim as the block's content, and the shim at the
      // top of src/main.ts feeds it back to vite-ssg's deserializeState
      // unchanged. Every prerendered page (including 404.html) carries
      // the script, so walk the whole tree.
      const htmlFiles: string[] = []
      const walk = (dir: string): void => {
        for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
          const full = path.join(dir, entry.name)
          if (entry.isDirectory()) walk(full)
          else if (entry.name.endsWith('.html')) htmlFiles.push(full)
        }
      }
      walk(distDir)

      const stateScript = /<script>window\.__INITIAL_STATE__=(".*?")<\/script>/s
      let rewritten = 0
      for (const file of htmlFiles) {
        const html = fs.readFileSync(file, 'utf-8')
        if (!stateScript.test(html)) continue
        fs.writeFileSync(
          file,
          html.replace(
            stateScript,
            '<script type="application/json" id="__INITIAL_STATE__">$1</script>'
          )
        )
        rewritten++
      }
      // eslint-disable-next-line no-console
      console.log(`[csp] state script -> JSON data block in ${rewritten} pages`)

      // Bare /admin shell: the Vercel rewrite used to send /admin/* to "/",
      // so admin routes hydrated against prerendered HOMEPAGE DOM — a
      // guaranteed "Hydration completed but contains mismatches" plus a
      // homepage flash before the admin chunk mounted. admin.html is
      // index.html with an EMPTY app div (main.ts skips hydration when the
      // container is empty and mounts clean) and a noindex belt on top of
      // robots.txt. The homepage __INITIAL_STATE__ block stays: the shim in
      // main.ts always feeds it to pinia, exactly as it did when /admin was
      // served index.html verbatim.
      const indexHtml = fs.readFileSync(path.join(distDir, 'index.html'), 'utf-8')
      const appStart = indexHtml.indexOf('<div id="app"')
      const stateIdx = indexHtml.indexOf(
        '<script type="application/json" id="__INITIAL_STATE__">',
        appStart
      )
      const appClose = indexHtml.lastIndexOf('</div>', stateIdx)
      if (appStart === -1 || stateIdx === -1 || appClose <= appStart) {
        throw new Error('[admin-shell] index.html anatomy changed; refusing to emit admin.html')
      }
      const adminHtml = (
        indexHtml.slice(0, appStart) +
        '<div id="app"></div>' +
        indexHtml.slice(appClose + '</div>'.length)
      ).replace('</head>', '<meta name="robots" content="noindex"></head>')
      if (!adminHtml.includes('<div id="app"></div>') || !adminHtml.includes('noindex')) {
        throw new Error('[admin-shell] emitted shell failed its own invariants')
      }
      fs.writeFileSync(path.join(distDir, 'admin.html'), adminHtml)
      // eslint-disable-next-line no-console
      console.log('[admin-shell] bare admin.html emitted')

      // RSS for /writing from the same markdown content the
      // app builds from. The frontmatter parse here is a deliberate tiny
      // duplicate of src/data/writing.ts (this hook runs in node, the
      // data module builds for the app) — keep the two in sync.
      const writingDir = path.resolve(import.meta.dirname, 'content/writing')
      if (fs.existsSync(writingDir)) {
        const escapeXml = (s: string): string =>
          s
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
        const posts = fs
          .readdirSync(writingDir)
          .filter(f => f.endsWith('.md') && f !== 'README.md')
          .map(f => {
            const text = fs.readFileSync(path.join(writingDir, f), 'utf-8').replace(/\r\n/g, '\n')
            const meta: Record<string, string> = {}
            if (text.startsWith('---\n')) {
              const end = text.indexOf('\n---', 4)
              if (end !== -1) {
                for (const line of text.slice(4, end).split('\n')) {
                  const sep = line.indexOf(':')
                  if (sep === -1) continue
                  meta[line.slice(0, sep).trim()] = line
                    .slice(sep + 1)
                    .trim()
                    .replace(/^['"]|['"]$/g, '')
                }
              }
            }
            return { file: f, meta }
          })
          .filter(p => p.meta.title && p.meta.date && p.meta.draft !== 'true')
          .sort((a, b) => (b.meta.date ?? '').localeCompare(a.meta.date ?? ''))

        const items = posts
          .map(p => {
            const slug = p.meta.slug || p.file.replace(/\.md$/, '')
            const url = `https://dashti.se/writing/${slug}`
            return `    <item>\n      <title>${escapeXml(p.meta.title)}</title>\n      <link>${url}</link>\n      <guid>${url}</guid>\n      <pubDate>${new Date(`${p.meta.date}T00:00:00Z`).toUTCString()}</pubDate>\n      <description>${escapeXml(p.meta.description ?? '')}</description>\n    </item>`
          })
          .join('\n')
        const rss = `<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0">\n  <channel>\n    <title>David Dashti — Writing</title>\n    <link>https://dashti.se/writing</link>\n    <description>Writing on premarket cybersecurity and the security of medical software.</description>\n    <language>en</language>\n${items}\n  </channel>\n</rss>\n`
        fs.mkdirSync(path.join(distDir, 'writing'), { recursive: true })
        fs.writeFileSync(path.join(distDir, 'writing', 'rss.xml'), rss)
        // eslint-disable-next-line no-console
        console.log(`[rss] writing feed emitted (${posts.length} items)`)
      }

      const sitemapPath = path.join(distDir, 'sitemap.xml')
      const experienceDir = path.join(distDir, 'experience')
      if (!fs.existsSync(sitemapPath) || !fs.existsSync(experienceDir)) return

      const ids = fs
        .readdirSync(experienceDir)
        .filter(f => f.endsWith('.html'))
        .map(f => f.replace(/\.html$/, ''))
        .sort()
      if (ids.length === 0) return

      let xml = fs.readFileSync(sitemapPath, 'utf-8')
      // Idempotent: key off the generated marker, not '/experience/' — the
      // static base contains that substring in a comment.
      if (xml.includes('auto-generated from prerendered routes')) return

      // Derive lastmod from the company's updated_at baked into
      // the page's __INITIAL_STATE__ — a fresh build no longer claims every
      // page changed today, so Google keeps trusting the sitemap.
      const buildDate = new Date().toISOString().slice(0, 10)
      const lastmodFor = (id: string): string => {
        try {
          const html = fs.readFileSync(path.join(experienceDir, `${id}.html`), 'utf-8')
          const m = html.match(
            /<script type="application\/json" id="__INITIAL_STATE__">(".*?")<\/script>/s
          )
          if (!m) return buildDate
          const state = JSON.parse(JSON.parse(m[1]))
          const updated = state?.pinia?.experienceDetail?.byId?.[id]?.updated_at
          return typeof updated === 'string' ? updated.slice(0, 10) : buildDate
        } catch {
          return buildDate
        }
      }
      // The homepage lastmod was a hand-typed literal in public/sitemap.xml
      // and had been frozen at 2026-07-20 across every deploy since — the
      // priority-1.0 page telling Google "nothing here has changed" during
      // an active push of homepage keyword and copy changes. HEAD's commit
      // date is the honest signal: the prerendered homepage is a pure
      // function of the commit, so a redeploy of the same commit reports the
      // same date (no crying-wolf, as with the experience lastmod above)
      // while a real content change moves it. Falls back to the build date
      // if git is unavailable in the build container.
      let homeLastmod = buildDate
      try {
        homeLastmod = execFileSync('git', ['log', '-1', '--format=%cs'], {
          cwd: import.meta.dirname,
          encoding: 'utf-8',
          stdio: ['ignore', 'pipe', 'ignore']
        }).trim()
        if (!/^\d{4}-\d{2}-\d{2}$/.test(homeLastmod)) homeLastmod = buildDate
      } catch {
        homeLastmod = buildDate
      }
      xml = xml.replace(
        /(<loc>https:\/\/dashti\.se\/<\/loc>\s*<lastmod>)[^<]*(<\/lastmod>)/,
        `$1${homeLastmod}$2`
      )

      const entries = ids
        .map(
          id =>
            `    <url>\n        <loc>https://dashti.se/experience/${id}</loc>\n        <lastmod>${lastmodFor(id)}</lastmod>\n        <changefreq>monthly</changefreq>\n        <priority>0.7</priority>\n    </url>`
        )
        .join('\n')

      xml = xml.replace(
        '</urlset>',
        `\n    <!-- Experience detail pages (auto-generated from prerendered routes) -->\n${entries}\n</urlset>`
      )
      fs.writeFileSync(sitemapPath, xml)
      // eslint-disable-next-line no-console
      console.log(`[sitemap] injected ${ids.length} experience detail routes`)
    }
  },
  plugins: [
    vue(),
    tailwindcss(),
    // PWA with Workbox for better offline support
    VitePWA({
      registerType: 'autoUpdate',
      // Nothing from public/ is precached — logos, previews and manifest
      // icons are fetched on demand and land in the runtime image cache.
      // includeAssets images/*.{svg,webp,png} used to push ~1.5MB (854KB
      // preview.png, 296KB icon-512, 176KB scania.svg, ...) into every
      // visitor's precache, and vite-plugin-pwa additionally injects
      // manifest.icons unless told not to.
      includeManifestIcons: false,
      manifest: {
        name: 'David Dashti',
        short_name: 'David Dashti',
        description: 'Product security for medical software — securing medical devices',
        theme_color: '#2f88e8',
        background_color: '#f8fafc',
        display: 'standalone',
        start_url: '/',
        scope: '/',
        orientation: 'portrait-primary',
        prefer_related_applications: false,
        lang: 'en',
        categories: ['business', 'healthcare', 'cybersecurity'],
        icons: [
          {
            src: '/images/D.svg',
            sizes: 'any',
            type: 'image/svg+xml',
            purpose: 'any'
          },
          {
            src: '/images/icon-192.png',
            sizes: '192x192',
            type: 'image/png',
            purpose: 'any'
          },
          {
            src: '/images/icon-512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'any'
          },
          {
            src: '/images/icon-512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable'
          }
        ],
        screenshots: [
          {
            // 1200x800 is the file's ACTUAL intrinsic size. It declared
            // 1920x1080 (wrong on both axes AND aspect ratio) — Chrome
            // validates declared-vs-decoded and silently drops a screenshot
            // that disagrees, so the richer install UI this entry exists to
            // trigger never appeared.
            src: '/images/optimized/stockholm-desktop.webp',
            sizes: '1200x800',
            type: 'image/webp',
            form_factor: 'wide',
            label: 'Desktop view of portfolio'
          }
        ],
        shortcuts: [
          {
            name: 'Experience',
            url: '/#experience',
            description: 'View professional experience'
          },
          {
            name: 'Education',
            url: '/#education',
            description: 'View educational background'
          },
          {
            name: 'Projects',
            url: '/#projects',
            description: 'View GitHub projects'
          }
          // No 'Contact' shortcut: it pointed at '/#contact' and no element
          // with that id has ever existed (the sections are #experience,
          // #education, #publications, #projects). Installed-PWA users who
          // picked it were dropped at the top of the homepage with nothing
          // highlighted. Contact is LinkedIn-only and lives in the footer.
        ]
      },
      workbox: {
        // Precache the app shell only. SVGs (company logos) and images go
        // through the runtime image-cache instead of inflating every
        // visitor's SW install.
        globPatterns: ['**/*.{js,css,html,ico,woff2}'],
        globIgnores: [
          '**/images/stockholm*',
          '**/images/optimized/*',
          // Admin bundle stays out of the install-time precache (one user
          // needs it); the asset-cache runtime rule below picks it up on
          // first use so offline revisits still work. (The three-* ignore
          // died with the starfield — the Canvas2D field ships in
          // the app chunk.)
          '**/Admin*',
          // The 8 prerendered experience pages were ~248KB of
          // precache whose revision hashes churn every deploy — returning
          // visitors re-downloaded all of them each time. Their navigations
          // are left to the network (see navigateFallbackDenylist below), so
          // opening one directly while offline shows the browser's offline
          // page. An in-app navigation to one is a client route change: the
          // (still-precached) ExperienceDetail chunk renders either api-cache
          // data (<=5 min old) or the designed amber retry state. The chunk
          // MUST stay in the precache — without it an offline in-app
          // navigation cannot load the page's code: main.ts's stale-chunk
          // handler reloads the page the visitor is on, and the navigation
          // dead-ends there instead of reaching the retry UI.
          '**/experience/*.html',
          // The bare /admin shell (emitted in onFinished): pointless weight
          // in every public visitor's precache, and admin must always hit
          // the network anyway (see navigateFallbackDenylist below).
          '**/admin.html',
          // Non-Latin Geist/Geist Mono subsets the browser never requests
          // on an English-only site; the font-cache runtime rule would
          // still pick them up if unicode-range ever matched. The globs
          // cover both families (geist-cyrillic-* and geist-mono-cyrillic-*).
          '**/fonts/geist*cyrillic*',
          '**/fonts/geist*vietnamese*',
          // Symbols subsets: decorative codepoints nothing on the site uses.
          '**/fonts/geist*symbols*'
        ],
        // Backstop against a single chunk bloating the precache
        maximumFileSizeToCacheInBytes: 1024 * 1024,
        // Navigations to real files (writing/rss.xml, images) must hit the
        // network, not the SPA shell — without this denylist an
        // offline-capable SW could answer a click on such a link with
        // index.html. Extension-suffixed paths are never SPA routes here.
        // /cv is denylisted too: the route was removed, so a returning
        // visitor's SW must let /cv reach the Vercel edge 301 (-> home)
        // instead of serving the cached shell, which would client-side 404
        // on the removed route.
        // /admin is denylisted so the SW never answers an admin navigation
        // with the precached homepage shell — it must reach the Vercel edge,
        // which rewrites /admin/* to the bare admin.html (empty app div, no
        // hydration mismatch, no homepage flash).
        // /experience/ is denylisted because its pages are not precached
        // (globIgnores above): the fallback would answer them, online as well
        // as offline, with index.html, the homepage's prerendered markup — a
        // homepage flash, a hydration mismatch and the page's own baked state
        // unused. The network serves each its own prerendered page.
        navigateFallbackDenylist: [/\/[^/]+\.[a-z0-9]+$/i, /^\/cv$/, /^\/admin/, /^\/experience\//],
        // Runtime caching strategies
        runtimeCaching: [
          {
            // Hashed build chunks not in the precache (Admin*, three-*).
            // Content-hashed filenames are immutable, so cache-first is
            // safe; new deploys produce new URLs.
            urlPattern: /\/assets\/.*\.(?:js|css)$/i,
            handler: 'CacheFirst',
            options: {
              cacheName: 'asset-cache',
              expiration: {
                maxEntries: 80,
                maxAgeSeconds: 60 * 60 * 24 * 30 // 30 days
              }
            }
          },
          {
            // Public API GETs: network-first, short-lived offline fallback.
            // An allowlist of public reads: Workbox ignores response
            // Cache-Control, so a cached admin or auth payload would survive
            // logout in CacheStorage. A read not listed here is not cached.
            urlPattern:
              /^https?:\/\/[^/]+\/api\/v1\/(?:(?:companies|skills|projects|education|documents)\/?(?:[0-9a-f-]{36}\/?)?|oss\/contributions\/?|github\/stats\/[A-Za-z0-9-]+)(?:\?.*)?$/i,
            handler: 'NetworkFirst',
            options: {
              cacheName: 'api-cache',
              expiration: {
                maxEntries: 50,
                maxAgeSeconds: 60 * 5 // 5 minutes — matches backend stats TTL
              },
              networkTimeoutSeconds: 10,
              cacheableResponse: {
                // 200 only. Status 0 is an OPAQUE response — the body of a
                // no-cors cross-origin fetch, which is unreadable by
                // definition. The app talks to the API with credentialed
                // CORS requests that always carry a real status, so a 0 here
                // could only ever cache something the app cannot parse and
                // then serve it from cache for 5 minutes as if it were data.
                statuses: [200]
              }
            }
          },
          {
            // Cache images (cache-first)
            urlPattern: /\.(?:png|jpg|jpeg|svg|gif|webp|avif)$/i,
            handler: 'CacheFirst',
            options: {
              cacheName: 'image-cache',
              expiration: {
                maxEntries: 100,
                maxAgeSeconds: 60 * 60 * 24 * 30 // 30 days
              }
            }
          },
          {
            // Cache fonts (cache-first). Fonts are self-hosted (fontsource
            // woff2 in the bundle) — the old google-fonts route matched
            // nothing and CSP connect/font-src would have blocked it anyway
            // (deleted as dead config).
            urlPattern: /\.(?:woff|woff2|ttf|eot)$/i,
            handler: 'CacheFirst',
            options: {
              cacheName: 'font-cache',
              expiration: {
                maxEntries: 20,
                maxAgeSeconds: 60 * 60 * 24 * 365 // 1 year
              }
            }
          }
        ],
        // Skip waiting to activate new service worker immediately
        skipWaiting: true,
        clientsClaim: true,
        // Clean up old caches
        cleanupOutdatedCaches: true
      },
      devOptions: {
        enabled: false // Disable in development
      }
    }),
    // Bundle analyzer (optional, only in analysis mode)
    process.env.ANALYZE &&
      visualizer({
        open: true,
        filename: 'dist/stats.html',
        gzipSize: true,
        brotliSize: true
      }),
    // Sentry sourcemap upload — only when a token is present at build time
    // (see SENTRY_UPLOAD_ENABLED above). Must come after all
    // code-emitting plugins so it sees the final chunks.
    SENTRY_UPLOAD_ENABLED &&
      sentryVitePlugin({
        org: process.env.SENTRY_ORG,
        project: process.env.SENTRY_PROJECT,
        authToken: process.env.SENTRY_AUTH_TOKEN,
        telemetry: false,
        sourcemaps: {
          filesToDeleteAfterUpload: ['dist/**/*.map']
        }
      })
  ],
  // Compile-time constants (declared in src/vite-env.d.ts; vitest.config.ts
  // pins its own test values since Vitest never reads this file).
  define: {
    __BUILD_COMMIT__: JSON.stringify(BUILD_COMMIT),
    __BUILD_DATE__: JSON.stringify(new Date().toISOString().slice(0, 10)),
    // Sentry's own build-time flags. Its published bundles ship every debug
    // log guarded by `typeof __SENTRY_DEBUG__ === 'undefined' || __SENTRY_DEBUG__`,
    // so leaving the flag undefined — as this config did until 2026-09-20 —
    // keeps ALL of it: 12 unreplaced references were measured in the deployed
    // chunk. Defining it false lets the minifier drop those branches.
    // Tracing is deliberately left alone (we use browserTracingIntegration);
    // do not add __SENTRY_TRACING__: false without removing that integration.
    __SENTRY_DEBUG__: 'false'
  },
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src')
    }
  },
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true
      }
    }
  },
  build: {
    // Production build optimizations. es2022 (vite 8's default floor is
    // higher still — baseline-widely-available — but stay explicit so a
    // future default change can't silently move the target).
    target: 'es2022',
    outDir: 'dist',
    assetsDir: 'assets',
    // 'hidden': maps generated without sourceMappingURL comments; uploaded
    // to Sentry then deleted (see SENTRY_UPLOAD_ENABLED above)
    sourcemap: SENTRY_UPLOAD_ENABLED ? 'hidden' : false,
    minify: 'terser',
    terserOptions: {
      compress: {
        // No drop_console here: it deleted console.error/warn too,
        // breaking logger.ts's "errors always logged in production" contract.
        // pure_funcs below strips only the noisy tiers.
        drop_debugger: true,
        pure_funcs: ['console.log', 'console.info', 'console.debug'],
        passes: 2 // Run compression twice for better results
      }
      // mangle.safari10 dropped with the es2022 target: Safari 10 cannot
      // run es2022 output anyway, so the workaround was dead weight.
    },
    // vite 8 (Rolldown): rollupOptions -> rolldownOptions, and no custom
    // chunk grouping. On Rolldown 1.2.1 any custom vendor grouping
    // (output.codeSplitting.groups or the deprecated manualChunks, with
    // either minifier) emitted an axios-bearing chunk that threw at module
    // scope ("TypeError: e is not a function": the cross-chunk export
    // helper was consumed before its chunk initialized), so the app never
    // mounted. vite 8.2.2 with Rolldown 1.2.5 passed a 6-boot pageerror
    // probe (six fresh Chromium boots, failing on any pageerror) 6 of 6 at
    // 957bb6d on 2026-08-24. Named vendor groups stay out on measurement:
    // with the default splitting the eager total came out about 7 KB below
    // the vite 7 build, which had named groups, and marked stays in the
    // lazy WritingArticleView chunk unaided, so groups would buy only finer
    // vendor caching. They would also reopen the init-order risk.
    // verify-dist-invariants.mjs checks that marked stays out of the eager
    // graph, but it reads the built files without running them, so none of
    // its checks sees module-init order. A probe result holds only for the
    // toolchain and config it ran on, so run it again with the groups in
    // place before adding them back.
    rolldownOptions: {
      output: {
        // Asset naming for cache busting
        chunkFileNames: 'assets/js/[name]-[hash].js',
        entryFileNames: 'assets/js/[name]-[hash].js',
        assetFileNames: assetInfo => {
          // Organize assets by type. Rolldown deprecates the singular
          // assetInfo.name in favor of names[] — fall back for safety.
          const assetName = assetInfo.names?.[0] ?? ''
          const info = assetName.split('.')
          let extType = info[info.length - 1]
          if (/\.(png|jpe?g|svg|gif|tiff|bmp|ico|webp)$/i.test(assetName)) {
            extType = 'img'
          } else if (/\.(woff2?|eot|ttf|otf)$/i.test(assetName)) {
            extType = 'fonts'
          }
          return `assets/${extType}/[name]-[hash].[ext]`
        }
      }
    },
    // Chunk size warning limit (in KB) - stricter for performance budget
    chunkSizeWarningLimit: 200,
    // CSS code splitting
    cssCodeSplit: true,
    // Report compressed size
    reportCompressedSize: true,
    // Aggressive minification
    cssMinify: true
  },
  // Optimize dependencies
  optimizeDeps: {
    include: ['vue', 'vue-router', 'pinia', '@vueuse/core', 'axios']
  }
})
