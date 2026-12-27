/**
 * `vite-ssg build` with NODE_ENV set before anything loads Vue.
 *
 * vite-ssg 29.1.0 imports @unhead/vue/server, and with it Vue, as its own
 * module loads. Vite sets NODE_ENV=production only later, when the build
 * resolves its config, and by then Node holds Vue's development files for the
 * rest of the process. Their template compiler keeps template comments, so
 * every source note in a template would ship in the baked pages and in the
 * app chunk. Invariant 10 in verify-dist-invariants.mjs fails such a build;
 * once `vite-ssg build` alone passes it, this file can go.
 */
process.env.NODE_ENV ||= 'production'

const { build } = await import('vite-ssg/node')
await build()
