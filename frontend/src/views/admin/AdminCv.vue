<template>
  <div class="admin-cv">
    <!-- Everything except the rendered CV is print:hidden so Ctrl+P / the
         Print button produces just the CV document. -->
    <div class="print:hidden">
      <div class="admin-header">
        <h2>CV Export</h2>
        <div class="header-actions">
          <button
            class="btn-save btn-secondary"
            type="button"
            :disabled="!exportData"
            @click="downloadJson"
          >
            Download JSON
          </button>
          <button
            class="btn-save btn-primary"
            type="button"
            :disabled="!exportData"
            @click="printCv"
          >
            Print / Save as PDF
          </button>
        </div>
      </div>

      <!-- Print and Download stay disabled while no CV is built; this says why. -->
      <p v-if="exportError" class="error-alert" role="alert">{{ exportError }}</p>

      <p class="intro">
        The public site is your CV — there is no public CV page. This screen assembles a complete,
        downloadable CV from the data you already maintain:
        <strong>Experience, Education and Skills come straight from their own admin pages</strong>,
        so keeping the site current keeps this CV current. Here you edit the profile prose and your
        private contact (never shown publicly), then print to PDF or download the JSON.
      </p>

      <!-- The date/URL stamped on a printed page is the BROWSER's print
           chrome, not this page — no stylesheet can remove it. The one thing
           that does is this checkbox, so say so where the printing happens. -->
      <p class="print-hint" role="note">
        [!] In the print dialog, open <strong>More settings</strong> and untick
        <strong>"Headers and footers"</strong> — otherwise the browser stamps a timestamp and URL on
        every page. The browser remembers the choice.
      </p>

      <form v-if="profile" class="cv-form" @submit.prevent="save">
        <fieldset>
          <legend>Identity &amp; headline</legend>
          <div class="form-group">
            <label for="cv-name">Name</label>
            <input id="cv-name" v-model="profile.name" type="text" class="form-control" />
          </div>
          <div class="form-group">
            <label for="cv-label">Headline / label</label>
            <input id="cv-label" v-model="profile.label" type="text" class="form-control" />
          </div>
          <div class="form-group">
            <label for="cv-summary">Summary</label>
            <textarea
              id="cv-summary"
              v-model="profile.summary"
              class="form-control"
              rows="4"
              aria-describedby="cv-summary-hint"
            ></textarea>
            <span id="cv-summary-hint" class="field-hint">
              Placeholders <code>{merged_prs}</code>, <code>{merged_projects}</code>,
              <code>{security_merged_prs}</code> and <code>{security_tools}</code> are filled in
              from the open-source data when the CV is built. Any other brace stops the build.
            </span>
          </div>
          <div class="form-group">
            <label for="cv-focus">Current focus</label>
            <textarea
              id="cv-focus"
              v-model="profile.focus"
              class="form-control"
              rows="2"
            ></textarea>
          </div>
        </fieldset>

        <fieldset>
          <legend>Location &amp; links</legend>
          <div class="form-row">
            <div class="form-group">
              <label for="cv-city">City</label>
              <input
                id="cv-city"
                v-model="profile.location_city"
                type="text"
                class="form-control"
              />
            </div>
            <div class="form-group">
              <label for="cv-region">Region</label>
              <input
                id="cv-region"
                v-model="profile.location_region"
                type="text"
                class="form-control"
              />
            </div>
            <div class="form-group">
              <label for="cv-country">Country code</label>
              <input
                id="cv-country"
                v-model="profile.location_country"
                type="text"
                maxlength="2"
                class="form-control"
              />
            </div>
          </div>
          <div class="form-group">
            <label for="cv-url">Website URL</label>
            <input id="cv-url" v-model="profile.url" type="url" class="form-control" />
          </div>
          <div class="form-row">
            <div class="form-group">
              <label for="cv-linkedin">LinkedIn URL</label>
              <input
                id="cv-linkedin"
                v-model="profile.linkedin_url"
                type="url"
                class="form-control"
              />
            </div>
            <div class="form-group">
              <label for="cv-github">GitHub URL</label>
              <input id="cv-github" v-model="profile.github_url" type="url" class="form-control" />
            </div>
          </div>
        </fieldset>

        <fieldset>
          <legend>Private contact</legend>
          <p class="fieldset-note">
            Stored only in the admin-gated database and rendered only on the downloaded CV — never
            on the public site, the API, or the site bundle.
          </p>
          <div class="form-row">
            <div class="form-group">
              <label for="cv-email">Email</label>
              <input id="cv-email" v-model="profile.email" type="email" class="form-control" />
            </div>
            <div class="form-group">
              <label for="cv-phone">Phone</label>
              <input id="cv-phone" v-model="profile.phone" type="tel" class="form-control" />
            </div>
          </div>
          <div class="form-group">
            <label for="cv-personnummer">Personnummer (optional)</label>
            <input
              id="cv-personnummer"
              v-model="profile.personnummer"
              type="text"
              class="form-control"
              autocomplete="off"
            />
            <span class="field-hint">
              Leave blank unless an employer requires it — modern Swedish CVs omit it, and it is
              needless identity-theft exposure. Blank means it never appears on the CV.
            </span>
          </div>

          <div class="form-group">
            <label for="cv-photo">Headshot (optional)</label>
            <div class="photo-row">
              <img v-if="profile.photo" :src="profile.photo" alt="" class="photo-thumb" />
              <div v-else class="photo-thumb photo-thumb--empty" aria-hidden="true">No photo</div>
              <div class="photo-actions">
                <input
                  id="cv-photo"
                  ref="photoInput"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  class="form-control"
                  @change="onPhotoSelected"
                />
                <button
                  v-if="profile.photo"
                  type="button"
                  class="btn-row-action"
                  @click="clearPhoto"
                >
                  Remove photo
                </button>
              </div>
            </div>
            <span v-if="photoError" class="field-hint field-hint--error">{{ photoError }}</span>
            <span class="field-hint">
              Stored in the admin-gated database as an embedded image, not as a file on the public
              site — so it is never world-readable. Square images work best; the CV crops it to a
              circle. Leave empty to print the CV without a photo (usual for US/UK applications).
            </span>
          </div>
        </fieldset>

        <fieldset>
          <legend>Languages</legend>
          <div v-for="(lang, index) in profile.languages" :key="index" class="lang-row">
            <input
              v-model="lang.language"
              type="text"
              class="form-control"
              placeholder="Language"
              :aria-label="`Language ${index + 1}`"
            />
            <input
              v-model="lang.fluency"
              type="text"
              class="form-control"
              placeholder="Fluency"
              :aria-label="`Fluency ${index + 1}`"
            />
            <button
              type="button"
              class="btn-row-action btn-row-delete btn-danger"
              @click="removeLanguage(index)"
            >
              Remove
            </button>
          </div>
          <button type="button" class="btn-cancel btn-secondary" @click="addLanguage">
            Add language
          </button>
        </fieldset>

        <fieldset>
          <legend>Other (Övrigt)</legend>
          <span class="field-hint">
            Logistics one-liners (e.g. B-körkort). Rendered as the LAST section of the CV — never
            under Certificates.
          </span>
          <div v-for="(_, index) in profile.other_items" :key="index" class="other-row">
            <input
              v-model="profile.other_items[index]"
              type="text"
              class="form-control"
              placeholder="e.g. B-körkort (category B driving licence)"
              :aria-label="`Other item ${index + 1}`"
            />
            <button
              type="button"
              class="btn-row-action btn-row-delete btn-danger"
              @click="removeOtherItem(index)"
            >
              Remove
            </button>
          </div>
          <button type="button" class="btn-cancel btn-secondary" @click="addOtherItem">
            Add item
          </button>
        </fieldset>

        <div class="form-actions">
          <button
            type="submit"
            class="btn-save btn-primary"
            :disabled="isSaving"
            :aria-busy="isSaving"
          >
            <span v-if="isSaving">Saving…</span>
            <span v-else>Save profile</span>
          </button>
        </div>
      </form>

      <p v-else-if="loadError" class="text-muted">{{ loadError }}</p>
      <p v-else class="text-muted">Loading…</p>

      <h3 v-if="exportData" class="preview-title">Preview</h3>
    </div>

    <!-- The one thing that prints. -->
    <div v-if="exportData" class="cv-preview">
      <CvDocument :resume="exportData" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import api from '../../api/client'
import { useAuthStore } from '../../stores/auth'
import { apiLogger } from '../../utils/logger'
import { getErrorMessage } from '../../utils/typeGuards'
import { useToast } from '@/composables/useToast'
import CvDocument from '@/components/cv/CvDocument.vue'
import type { CvProfile, CvResume } from '@/types/cv'

const router = useRouter()
const authStore = useAuthStore()
const toast = useToast()

const profile = ref<CvProfile | null>(null)
const exportData = ref<CvResume | null>(null)
const isSaving = ref<boolean>(false)
const loadError = ref<string | null>(null)
// Why the last GET /export failed, with the server's detail; null once one succeeds.
const exportError = ref<string | null>(null)

const photoInput = ref<HTMLInputElement | null>(null)
const photoError = ref<string | null>(null)

// Keep this under the backend's 700_000-char ceiling with room to spare: a
// 600x600 q90 JPEG is ~87k chars, and base64 inflates bytes by ~4/3.
const PHOTO_MAX_BYTES = 400 * 1024

const onPhotoSelected = async (event: Event): Promise<void> => {
  photoError.value = null
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file || !profile.value) return

  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
    photoError.value = 'Use a JPEG, PNG or WebP image.'
    input.value = ''
    return
  }
  if (file.size > PHOTO_MAX_BYTES) {
    photoError.value = `That image is ${Math.round(file.size / 1024)} KB — keep it under ${
      PHOTO_MAX_BYTES / 1024
    } KB (a 600×600 JPEG is plenty for print).`
    input.value = ''
    return
  }

  try {
    profile.value.photo = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(String(reader.result))
      reader.onerror = () => reject(new Error('read failed'))
      reader.readAsDataURL(file)
    })
    toast.info('Photo loaded — press Save to store it')
  } catch {
    photoError.value = 'Could not read that file.'
  }
}

const clearPhoto = (): void => {
  if (!profile.value) return
  profile.value.photo = ''
  photoError.value = null
  if (photoInput.value) photoInput.value.value = ''
}

const fetchProfile = async (): Promise<void> => {
  const response = await api.get<CvProfile>('/api/v1/admin/cv/profile')
  // Guard against null JSON columns from a freshly-created singleton.
  response.data.languages = response.data.languages ?? []
  response.data.other_items = response.data.other_items ?? []
  response.data.photo = response.data.photo ?? ''
  profile.value = response.data
}

const fetchExport = async (): Promise<void> => {
  try {
    const response = await api.get<CvResume>('/api/v1/admin/cv/export')
    exportData.value = response.data
    exportError.value = null
  } catch (error) {
    // Print and Download act on exportData: clearing it keeps them from
    // printing or downloading a CV built before the failed request.
    exportData.value = null
    throw error
  }
}

const load = async (): Promise<void> => {
  loadError.value = null
  const [profileLoad, exportLoad] = await Promise.allSettled([fetchProfile(), fetchExport()])
  if (profileLoad.status === 'rejected') {
    apiLogger.error('Error loading CV data:', profileLoad.reason)
    loadError.value = 'Failed to load CV data.'
    toast.error('Failed to load CV data')
  }
  if (exportLoad.status === 'rejected') {
    apiLogger.error('Error building the CV:', exportLoad.reason)
    exportError.value = `The CV could not be built: ${getErrorMessage(exportLoad.reason)}`
  }
}

const save = async (): Promise<void> => {
  if (!profile.value || isSaving.value) return
  isSaving.value = true
  // True once the PUT has succeeded, so a failed export after it is not
  // reported as a failed save.
  let saved = false
  try {
    const p = profile.value
    await api.put('/api/v1/admin/cv/profile', {
      name: p.name,
      label: p.label,
      summary: p.summary,
      focus: p.focus,
      location_city: p.location_city,
      location_region: p.location_region,
      location_country: p.location_country,
      url: p.url,
      linkedin_url: p.linkedin_url,
      github_url: p.github_url,
      // Prune blank/whitespace rows: the backend requires a non-empty
      // language name (min_length=1), so an unfilled "Add language" row
      // would 422 the whole PUT and silently drop every other edit.
      languages: p.languages
        .map(l => ({ language: l.language.trim(), fluency: l.fluency.trim() }))
        .filter(l => l.language.length > 0),
      // Same pruning rationale as languages: the backend rejects blank items
      // (strip_whitespace + min_length=1), so an unfilled "Add item" row
      // would 422 the whole PUT and silently drop every other edit.
      other_items: p.other_items.map(item => item.trim()).filter(item => item.length > 0),
      email: p.email,
      phone: p.phone,
      personnummer: p.personnummer,
      photo: p.photo
    })
    saved = true
    // Re-assemble the export so the preview reflects the saved profile.
    await fetchExport()
    toast.success('CV profile saved')
  } catch (error) {
    if (saved) {
      apiLogger.error('Error building the CV after saving the profile:', error)
      const reason = getErrorMessage(error)
      const message = `The profile was saved, but the CV could not be built: ${reason}`
      exportError.value = message
      toast.error(message)
    } else {
      apiLogger.error('Error saving CV profile:', error)
      toast.error('Failed to save CV profile')
    }
  } finally {
    isSaving.value = false
  }
}

const addLanguage = (): void => {
  profile.value?.languages.push({ language: '', fluency: '' })
}

const removeLanguage = (index: number): void => {
  profile.value?.languages.splice(index, 1)
}

const addOtherItem = (): void => {
  profile.value?.other_items.push('')
}

const removeOtherItem = (index: number): void => {
  profile.value?.other_items.splice(index, 1)
}

const printCv = (): void => {
  window.print()
}

const slugify = (value: string): string =>
  value
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '') || 'cv'

const downloadJson = (): void => {
  if (!exportData.value) return
  const blob = new Blob([JSON.stringify(exportData.value, null, 2)], {
    type: 'application/json'
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = `${slugify(exportData.value.basics.name)}-cv.json`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}

onMounted(async (): Promise<void> => {
  if (!authStore.isAuthenticated) {
    router.push('/admin/login')
    return
  }
  await load()
})
</script>

<style scoped>
.admin-cv {
  padding: 2rem;
}

.admin-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
  gap: 1rem;
}

.header-actions {
  display: flex;
  gap: 0.75rem;
}

.intro {
  max-width: 60ch;
  margin-bottom: 1rem;
  color: var(--text-secondary);
  font-size: 0.9rem;
  line-height: 1.6;
}

.print-hint {
  max-width: 60ch;
  margin-bottom: 2rem;
  padding: 0.5rem 0.75rem;
  border-left: 3px solid var(--primary-600, #2563eb);
  background: var(--bg-secondary, #f8fafc);
  color: var(--text-secondary);
  font-size: 0.85rem;
  line-height: 1.5;
}

/* The .print-hint shape in the error-surface tokens, which swap in dark mode. */
.error-alert {
  max-width: 60ch;
  margin-bottom: 1rem;
  padding: 0.5rem 0.75rem;
  border-left: 3px solid var(--color-error, #dc2626);
  background: var(--error-bg, #fef2f2);
  color: var(--error-text, #b91c1c);
  font-size: 0.9rem;
  line-height: 1.5;
}

.cv-form fieldset {
  border: 1px solid var(--color-border);
  border-radius: 8px;
  padding: 1.25rem 1.25rem 0.75rem;
  margin-bottom: 1.5rem;
}

.cv-form legend {
  padding: 0 0.5rem;
  font-weight: 600;
  color: var(--text-primary);
}

.fieldset-note {
  margin: -0.25rem 0 1rem;
  font-size: 0.85rem;
  color: var(--text-tertiary);
}

.form-group {
  margin-bottom: 1rem;
}

.form-group label {
  display: block;
  margin-bottom: 0.25rem;
  font-weight: 500;
}

.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 1rem;
}

.form-row:has(#cv-country) {
  grid-template-columns: 2fr 2fr 1fr;
}

@media (max-width: 640px) {
  .form-row,
  .form-row:has(#cv-country) {
    grid-template-columns: 1fr;
  }
}

.form-control {
  width: 100%;
  padding: 0.5rem;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  background: var(--input-bg);
  color: var(--input-text);
}

.field-hint {
  display: block;
  margin-top: 0.35rem;
  font-size: 0.8rem;
  color: var(--text-tertiary);
}

.lang-row {
  display: grid;
  grid-template-columns: 2fr 2fr auto;
  gap: 0.75rem;
  margin-bottom: 0.75rem;
  align-items: center;
}

/* Other rows have one input + Remove, not the Languages rows' two inputs —
   reusing .lang-row's 3-track grid would trap the input at half width and
   stretch the Remove button across the middle track. */
.other-row {
  display: grid;
  grid-template-columns: 1fr auto;
  gap: 0.75rem;
  margin-bottom: 0.75rem;
  align-items: center;
}

.btn-save,
.btn-cancel {
  padding: var(--spacing-2) var(--spacing-4);
  border-radius: var(--radius-base);
  font-weight: var(--font-weight-medium);
  cursor: pointer;
  transition: all var(--transition-base) ease;
  border: none;
}

.btn-save.btn-primary {
  background: var(--color-primary);
  color: white;
}

.btn-save.btn-primary:hover:not(:disabled) {
  background: var(--color-primary-dark);
}

.btn-save.btn-secondary,
.btn-cancel.btn-secondary {
  background: transparent;
  color: var(--text-secondary);
  border: 1px solid var(--color-border);
}

.btn-save:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.btn-row-action {
  padding: 0.25rem 0.625rem;
  border-radius: var(--radius-base);
  font-size: 0.8125rem;
  font-weight: var(--font-weight-medium);
  border: 1px solid transparent;
  cursor: pointer;
}

.btn-row-delete {
  background: rgba(220, 38, 38, 0.12);
  color: #991b1b;
  border-color: rgba(220, 38, 38, 0.3);
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 0.5rem;
}

.preview-title {
  margin: 2rem 0 1rem;
  font-size: 1.25rem;
  font-weight: 600;
}

/* The document renders its own A4 sheet (fixed 794px) and casts its own
   shadow, so the wrapper only has to centre it and give it a backdrop to
   sit on. A border here would frame the page twice. */
.cv-preview {
  display: flex;
  justify-content: center;
  overflow-x: auto;
  padding: 24px 0;
  background: var(--bg-tertiary, #f1f5f9);
  border-radius: 8px;
}

.text-muted {
  color: var(--text-tertiary);
}

.photo-row {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.photo-thumb {
  width: 72px;
  height: 72px;
  flex-shrink: 0;
  border-radius: 50%;
  object-fit: cover;
  border: 1px solid var(--color-border);
}

.photo-thumb--empty {
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-tertiary, #f1f5f9);
  color: var(--text-tertiary);
  font-size: 0.7rem;
  text-align: center;
}

.photo-actions {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  min-width: 0;
}

.field-hint--error {
  color: var(--color-danger, #dc2626);
}

.btn-save:focus-visible,
.btn-cancel:focus-visible,
.btn-row-action:focus-visible {
  outline: 2px solid var(--color-primary);
  outline-offset: 2px;
}

/* Margins live HERE, not on the document element: element padding applies to
   the first page only, so putting them there let text run to the very top
   edge of pages 2 and 3. @page repeats them on every sheet. Values match the
   reference CV (62px sides, 27px bottom at 96dpi).

   TOP MARGIN IS 28px AND MUST STAY <= 31px. Chrome draws its own header (the
   date and the page <title>) INSIDE the top page margin, and only when that
   margin is big enough to hold it. Measured 2026-09-15 by printing a two-page
   document through Chromium's printToPDF at one-pixel margin steps and
   diffing the rendered output: the header appears at 32px and vanishes at
   31px or less (~8mm, which matches what others report). The reference 37px
   therefore stamped "9/15/26, 4:21 PM" and "CV Export | David Dashti" across
   the top of every exported CV, and no @media print rule could remove it — an
   earlier comment here concluded it was unfixable in CSS and told the reader
   to untick "Headers and footers" in the dialog on every single export. It is
   fixable: starve the margin and Chrome has nowhere to draw. Costs 9px of top
   whitespace.

   The bottom margin (27px) was already under the threshold, which is why the
   footer — URL and "1/2" — never appeared. cvPrintMargins.spec.ts pins both.

   Assumes the print dialog's Margins setting is "Default" (it takes the
   margin from here). Picking "None" or a Custom value overrides this rule,
   and then only the "Headers and footers" tickbox will do it. */
@page {
  size: A4;
  margin: 28px 62px 27px;
}

@media print {
  .admin-cv {
    padding: 0;
  }

  .cv-preview {
    display: block;
    padding: 0;
    overflow: visible;
    background: none;
    border-radius: 0;
  }
}

[data-theme='dark'] .admin-cv h2,
[data-theme='dark'] .admin-cv h3 {
  color: var(--text-primary, #f8fafc);
}

[data-theme='dark'] .form-group label,
[data-theme='dark'] .cv-form legend {
  color: var(--text-secondary, #cbd5e1);
}

[data-theme='dark'] .form-control {
  background: var(--bg-tertiary, #334155);
  border-color: var(--border-primary, #475569);
  color: var(--text-primary, #f8fafc);
}

[data-theme='dark'] .form-control:focus {
  border-color: var(--primary-400, #60a5fa);
  box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.4);
}

[data-theme='dark'] .cv-form fieldset {
  border-color: var(--border-primary, #475569);
}
</style>
