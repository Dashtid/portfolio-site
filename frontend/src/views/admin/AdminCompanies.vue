<template>
  <div class="admin-companies">
    <div class="page-header">
      <h2 class="page-title">Manage Experience</h2>
      <button class="add-button" @click="showAddForm = true">
        <svg
          class="icon"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          aria-hidden="true"
        >
          <path d="M12 4v16m8-8H4" />
        </svg>
        Add Company
      </button>
    </div>

    <!-- Companies List -->
    <div class="companies-grid">
      <div v-if="loading" class="loading-state">Loading companies...</div>

      <div v-else-if="companies.length === 0" class="empty-state">
        <p>No companies added yet.</p>
      </div>

      <div v-else class="company-cards">
        <div v-for="company in companies" :key="company.id" class="company-card">
          <div class="company-header">
            <h3 class="company-name">{{ company.name }}</h3>
            <AdminCardActions
              :item-name="company.name"
              :deleting="deletingIds.has(company.id)"
              @edit="editCompany(company)"
              @delete="deleteCompany(company.id)"
            />
          </div>

          <p class="company-title">{{ company.title }}</p>
          <p class="company-duration">
            {{ formatDate(company.start_date) }} -
            {{ company.end_date ? formatDate(company.end_date) : 'Present' }}
          </p>
          <p class="company-location">{{ company.location }}</p>
          <p class="company-description">{{ company.description }}</p>
        </div>
      </div>
    </div>

    <AdminFormModal
      :open="showAddForm || !!editingCompany"
      :title="editingCompany ? 'Edit Company' : 'Add New Company'"
      title-id="company-modal-title"
      @close="closeForm"
    >
      <form class="company-form" @submit.prevent="saveCompany">
        <div class="form-group">
          <label for="name">Company Name *</label>
          <input
            id="name"
            v-model="form.name"
            type="text"
            required
            class="form-input"
            :class="{ 'input-error': formErrors.name }"
            :aria-invalid="formErrors.name ? true : undefined"
            :aria-describedby="formErrors.name ? 'name-error' : undefined"
          />
          <span v-if="formErrors.name" id="name-error" role="alert" class="error-message">{{
            formErrors.name
          }}</span>
        </div>

        <div class="form-group">
          <label for="title">Job Title *</label>
          <input
            id="title"
            v-model="form.title"
            type="text"
            required
            class="form-input"
            :class="{ 'input-error': formErrors.title }"
            :aria-invalid="formErrors.title ? true : undefined"
            :aria-describedby="formErrors.title ? 'title-error' : undefined"
          />
          <span v-if="formErrors.title" id="title-error" role="alert" class="error-message">{{
            formErrors.title
          }}</span>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label for="start_date">Start Date *</label>
            <input
              id="start_date"
              v-model="form.start_date"
              type="date"
              required
              class="form-input"
              :class="{ 'input-error': formErrors.start_date }"
              :aria-invalid="formErrors.start_date ? true : undefined"
              :aria-describedby="formErrors.start_date ? 'start_date-error' : undefined"
            />
            <span
              v-if="formErrors.start_date"
              id="start_date-error"
              role="alert"
              class="error-message"
              >{{ formErrors.start_date }}</span
            >
          </div>

          <div class="form-group">
            <label for="end_date">End Date</label>
            <input
              id="end_date"
              v-model="form.end_date"
              type="date"
              class="form-input"
              :class="{ 'input-error': formErrors.end_date }"
              :aria-invalid="formErrors.end_date ? true : undefined"
              :aria-describedby="formErrors.end_date ? 'end_date-error' : undefined"
            />
            <span
              v-if="formErrors.end_date"
              id="end_date-error"
              role="alert"
              class="error-message"
              >{{ formErrors.end_date }}</span
            >
          </div>
        </div>

        <div class="form-group">
          <label for="location">Location</label>
          <input
            id="location"
            v-model="form.location"
            type="text"
            class="form-input"
            :class="{ 'input-error': formErrors.location }"
            :aria-invalid="formErrors.location ? true : undefined"
            :aria-describedby="formErrors.location ? 'location-error' : undefined"
          />
          <span v-if="formErrors.location" id="location-error" role="alert" class="error-message">{{
            formErrors.location
          }}</span>
        </div>

        <div class="form-group">
          <label for="description">Description</label>
          <textarea
            id="description"
            v-model="form.description"
            rows="4"
            class="form-textarea"
            :class="{ 'input-error': formErrors.description }"
            :aria-invalid="formErrors.description ? true : undefined"
            :aria-describedby="formErrors.description ? 'description-error' : undefined"
          ></textarea>
          <span
            v-if="formErrors.description"
            id="description-error"
            role="alert"
            class="error-message"
            >{{ formErrors.description }}</span
          >
        </div>

        <div class="form-group">
          <label for="website">Website</label>
          <input
            id="website"
            v-model="form.website"
            type="url"
            placeholder="https://example.com"
            class="form-input"
            :class="{ 'input-error': formErrors.website }"
            :aria-invalid="formErrors.website ? true : undefined"
            :aria-describedby="formErrors.website ? 'website-error' : undefined"
          />
          <span v-if="formErrors.website" id="website-error" role="alert" class="error-message">{{
            formErrors.website
          }}</span>
        </div>

        <div class="form-group">
          <label for="detailed_description"
            >Detailed description (shown on the experience page; a blank line starts a paragraph,
            **bold** and *italic* work)</label
          >
          <textarea
            id="detailed_description"
            v-model="form.detailed_description"
            rows="12"
            class="form-textarea"
            :class="{ 'input-error': formErrors.detailed_description }"
            :aria-invalid="formErrors.detailed_description ? true : undefined"
            :aria-describedby="
              formErrors.detailed_description ? 'detailed_description-error' : undefined
            "
          ></textarea>
          <span
            v-if="formErrors.detailed_description"
            id="detailed_description-error"
            role="alert"
            class="error-message"
            >{{ formErrors.detailed_description }}</span
          >
        </div>

        <div class="form-group">
          <label for="responsibilities">Responsibilities (one per line)</label>
          <textarea
            id="responsibilities"
            v-model="form.responsibilities"
            rows="6"
            class="form-textarea"
            :class="{ 'input-error': formErrors.responsibilities }"
            :aria-invalid="formErrors.responsibilities ? true : undefined"
            :aria-describedby="formErrors.responsibilities ? 'responsibilities-error' : undefined"
          ></textarea>
          <span
            v-if="formErrors.responsibilities"
            id="responsibilities-error"
            role="alert"
            class="error-message"
            >{{ formErrors.responsibilities }}</span
          >
        </div>

        <div class="form-group">
          <label for="outcomes">Outcomes (one per line)</label>
          <textarea
            id="outcomes"
            v-model="form.outcomes"
            rows="6"
            class="form-textarea"
            :class="{ 'input-error': formErrors.outcomes }"
            :aria-invalid="formErrors.outcomes ? true : undefined"
            :aria-describedby="formErrors.outcomes ? 'outcomes-error' : undefined"
          ></textarea>
          <span v-if="formErrors.outcomes" id="outcomes-error" role="alert" class="error-message">{{
            formErrors.outcomes
          }}</span>
        </div>

        <div class="form-group">
          <label for="technologies">Technologies (comma-separated)</label>
          <input
            id="technologies"
            v-model="technologiesInput"
            type="text"
            placeholder="Python, FastAPI, Docker"
            class="form-input"
          />
        </div>

        <div class="form-group">
          <label for="order_index">Display Order</label>
          <input
            id="order_index"
            v-model.number="form.order_index"
            type="number"
            min="0"
            class="form-input"
          />
        </div>

        <div class="form-actions">
          <button type="button" class="btn-cancel" :disabled="isSaving" @click="closeForm">
            Cancel
          </button>
          <button type="submit" class="btn-save" :disabled="isSaving" :aria-busy="isSaving">
            <span v-if="isSaving">Saving…</span>
            <span v-else>{{ editingCompany ? 'Update' : 'Add' }} Company</span>
          </button>
        </div>
      </form>
    </AdminFormModal>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import apiClient from '../../api/client'
import type { Company } from '@/types'
import { apiLogger } from '../../utils/logger'
import { useToast } from '@/composables/useToast'
import { useCommaSeparatedList } from '@/composables/useCommaSeparatedList'
import AdminFormModal from '@/components/admin/AdminFormModal.vue'
import AdminCardActions from '@/components/admin/AdminCardActions.vue'

const toast = useToast()

// Form data interface (extends Company with order_index)
interface CompanyFormData {
  name: string
  title: string
  start_date: string
  end_date: string
  location: string
  description: string
  website: string
  detailed_description: string
  // One item per line; saveCompany splits them into lists.
  responsibilities: string
  outcomes: string
  technologies: string[]
  order_index: number
}

// The website is the experience page's link and its Organization JSON-LD url,
// so it must be absolute: http:// or https://. (The backend's SAFE_URL_PATTERN
// also allows a relative path, which the url input refuses anyway.)
const WEBSITE_PATTERN = /^https?:\/\//i

// List fields arrive as arrays; a JSON string is parsed, and malformed JSON
// gives an empty list.
const parseList = (value: unknown): string[] => {
  if (Array.isArray(value)) return value
  if (typeof value === 'string' && value) {
    try {
      const parsed = JSON.parse(value)
      return Array.isArray(parsed) ? parsed : []
    } catch {
      return []
    }
  }
  return []
}

// One list item per line: each line trimmed, blank lines dropped.
const toLines = (text: string): string[] =>
  text
    .split('\n')
    .map(line => line.trim())
    .filter(line => line.length > 0)

// An edit sends these only when changed: the update is partial, so a field
// left as editCompany filled it keeps its stored value.
const TEXT_FIELDS = ['website', 'detailed_description', 'responsibilities', 'outcomes'] as const

// Data
const companies = ref<Company[]>([])
const loading = ref<boolean>(false)
// Re-entrancy guard so a double-click on Save can't fire two
// POSTs back-to-back. The button is also disabled visually while pending.
const isSaving = ref<boolean>(false)
// Per-row guard so a double-click on the delete icon can't fire
// two DELETEs. AdminCardActions emits a synchronous click; without this the
// second click reaches the API before fetchCompanies() removes the row.
const deletingIds = ref<Set<string>>(new Set())
const showAddForm = ref<boolean>(false)
const editingCompany = ref<Company | null>(null)
// The form as editCompany filled it
const loadedForm = ref<Partial<CompanyFormData>>({})

// Form data
const form = ref<CompanyFormData>({
  name: '',
  title: '',
  start_date: '',
  end_date: '',
  location: '',
  description: '',
  website: '',
  detailed_description: '',
  responsibilities: '',
  outcomes: '',
  technologies: [],
  order_index: 0
})

// Form validation errors
const formErrors = ref<Record<string, string>>({})

// Validation function
const validateForm = (): boolean => {
  formErrors.value = {}

  // Required fields
  if (!form.value.name.trim()) {
    formErrors.value.name = 'Company name is required'
  } else if (form.value.name.length > 200) {
    formErrors.value.name = 'Company name must be 200 characters or less'
  }

  if (!form.value.title.trim()) {
    formErrors.value.title = 'Job title is required'
  } else if (form.value.title.length > 200) {
    formErrors.value.title = 'Job title must be 200 characters or less'
  }

  if (!form.value.start_date) {
    formErrors.value.start_date = 'Start date is required'
  }

  // Date validation: end_date must be after start_date
  if (form.value.end_date && form.value.start_date) {
    const startDate = new Date(form.value.start_date)
    const endDate = new Date(form.value.end_date)
    if (endDate < startDate) {
      formErrors.value.end_date = 'End date must be after start date'
    }
  }

  // Description length limit
  if (form.value.description && form.value.description.length > 5000) {
    formErrors.value.description = 'Description must be 5000 characters or less'
  }

  // Location length limit
  if (form.value.location && form.value.location.length > 200) {
    formErrors.value.location = 'Location must be 200 characters or less'
  }

  // Website: an absolute http(s) URL
  const website = form.value.website.trim()
  if (website && !WEBSITE_PATTERN.test(website)) {
    formErrors.value.website = 'Website must start with http:// or https://'
  }

  // List limits: at most 50 items, each at most 200 characters
  const responsibilities = toLines(form.value.responsibilities)
  if (responsibilities.length > 50) {
    formErrors.value.responsibilities = 'Responsibilities must be 50 lines or fewer'
  } else if (responsibilities.some(item => item.length > 200)) {
    formErrors.value.responsibilities = 'Each responsibility must be 200 characters or less'
  }

  const outcomes = toLines(form.value.outcomes)
  if (outcomes.length > 50) {
    formErrors.value.outcomes = 'Outcomes must be 50 lines or fewer'
  } else if (outcomes.some(item => item.length > 200)) {
    formErrors.value.outcomes = 'Each outcome must be 200 characters or less'
  }

  return Object.keys(formErrors.value).length === 0
}

const technologiesInput = useCommaSeparatedList(form, 'technologies')

// Methods
const fetchCompanies = async (): Promise<void> => {
  loading.value = true
  try {
    const response = await apiClient.get<Company[]>('/api/v1/companies')
    companies.value = response.data
  } catch (error) {
    apiLogger.error('Error fetching companies:', error)
    toast.error('Failed to load companies')
  } finally {
    loading.value = false
  }
}

const editCompany = (company: Company): void => {
  editingCompany.value = company
  form.value = {
    name: company.name,
    title: company.title,
    start_date: company.start_date,
    end_date: company.end_date || '',
    location: company.location || '',
    description: company.description,
    website: company.website || '',
    detailed_description: company.detailed_description || '',
    responsibilities: parseList(company.responsibilities).join('\n'),
    outcomes: parseList(company.outcomes).join('\n'),
    technologies: parseList(company.technologies),
    order_index: (company as Company & { order_index?: number }).order_index || 0
  }
  loadedForm.value = { ...form.value }
}

const saveCompany = async (): Promise<void> => {
  // Validate form before submitting
  if (!validateForm()) {
    return
  }

  if (isSaving.value) return
  isSaving.value = true

  try {
    // CompanyCreate/CompanyUpdate expect technologies as a list and
    // end_date as date-or-null — Pydantic rejects a JSON string and an
    // empty-string date with 422, so normalize both before sending.
    const technologies = Array.isArray(form.value.technologies) ? form.value.technologies : []
    // The list textareas hold one item per line; empty fields are sent as null.
    const { website, detailed_description, responsibilities, outcomes, ...fields } = form.value
    const responsibilityList = toLines(responsibilities)
    const outcomeList = toLines(outcomes)
    const text = {
      website: website.trim() || null,
      detailed_description: detailed_description.trim() ? detailed_description : null,
      responsibilities: responsibilityList.length ? responsibilityList : null,
      outcomes: outcomeList.length ? outcomeList : null
    }
    const data: Record<string, unknown> = {
      ...fields,
      technologies,
      end_date: form.value.end_date || null
    }
    for (const key of TEXT_FIELDS) {
      if (!editingCompany.value || form.value[key] !== loadedForm.value[key]) data[key] = text[key]
    }

    if (editingCompany.value) {
      // Update existing
      await apiClient.put(`/api/v1/companies/${editingCompany.value.id}`, data)
      toast.success('Company updated successfully')
    } else {
      // Create new
      await apiClient.post('/api/v1/companies', data)
      toast.success('Company added successfully')
    }

    closeForm()
    fetchCompanies()
  } catch (error) {
    apiLogger.error('Error saving company:', error)
    toast.error('Failed to save company')
  } finally {
    isSaving.value = false
  }
}

const deleteCompany = async (id: string): Promise<void> => {
  if (deletingIds.value.has(id)) return
  if (!confirm('Are you sure you want to delete this company?')) {
    return
  }

  deletingIds.value.add(id)
  try {
    await apiClient.delete(`/api/v1/companies/${id}`)
    toast.success('Company deleted successfully')
    fetchCompanies()
  } catch (error) {
    apiLogger.error('Error deleting company:', error)
    toast.error('Failed to delete company')
  } finally {
    deletingIds.value.delete(id)
  }
}

const closeForm = (): void => {
  showAddForm.value = false
  editingCompany.value = null
  formErrors.value = {}
  form.value = {
    name: '',
    title: '',
    start_date: '',
    end_date: '',
    location: '',
    description: '',
    website: '',
    detailed_description: '',
    responsibilities: '',
    outcomes: '',
    technologies: [],
    order_index: 0
  }
}

const formatDate = (dateString: string | null | undefined): string => {
  if (!dateString) return ''
  const date = new Date(dateString)
  return date.toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short'
  })
}

// Lifecycle
onMounted((): void => {
  fetchCompanies()
})
</script>

<style scoped>
.admin-companies {
  /* No padding: .admin-content owns the gutter. A wrapper padding here stacked
     on top of it and pushed this panel's heading out of line with both the nav
     tabs and the panels that have no wrapper padding. */
  padding: 0;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: var(--spacing-6);
}

.page-title {
  font-size: var(--font-size-2xl);
  font-weight: var(--font-weight-bold);
  color: var(--color-slate-900);
  margin: 0;
}

.add-button {
  display: flex;
  align-items: center;
  gap: var(--spacing-2);
  padding: var(--spacing-2) var(--spacing-4);
  background: var(--color-primary);
  color: white;
  border: none;
  border-radius: var(--radius-base);
  font-weight: var(--font-weight-medium);
  cursor: pointer;
  transition: all var(--transition-base) ease;
}

.add-button:hover {
  background: var(--color-primary-dark, #1e40af);
  transform: translateY(-2px);
  box-shadow: var(--elevation-md);
}

.icon {
  width: 20px;
  height: 20px;
}

.icon-sm {
  width: 16px;
  height: 16px;
}

/* Companies Grid */
.companies-grid {
  background: white;
  padding: var(--spacing-6);
  border-radius: var(--radius-lg);
  border: 1px solid var(--color-slate-200);
}

.loading-state,
.empty-state {
  text-align: center;
  padding: var(--spacing-8);
  color: var(--color-slate-600);
}

.company-cards {
  display: grid;
  gap: var(--spacing-4);
}

.company-card {
  padding: var(--spacing-4);
  background: var(--color-slate-50);
  border-radius: var(--radius-base);
  border: 1px solid var(--color-slate-200);
  transition: all var(--transition-base) ease;
}

.company-card:hover {
  border-color: var(--color-primary);
  box-shadow: var(--elevation-sm);
}

.company-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: var(--spacing-2);
}

.company-name {
  font-size: var(--font-size-lg);
  font-weight: var(--font-weight-semibold);
  color: var(--color-slate-900);
  margin: 0;
}

.company-title {
  font-weight: var(--font-weight-medium);
  color: var(--color-primary);
  margin: 0 0 var(--spacing-1);
}

.company-duration {
  font-size: var(--font-size-sm);
  color: var(--color-slate-600);
  margin: 0 0 var(--spacing-1);
}

.company-location {
  font-size: var(--font-size-sm);
  color: var(--color-slate-600);
  margin: 0 0 var(--spacing-2);
}

.company-description {
  color: var(--color-slate-700);
  line-height: var(--line-height-relaxed);
  margin: 0;
}

/* Form */
.company-form {
  display: flex;
  flex-direction: column;
  gap: var(--spacing-4);
}

.form-group {
  display: flex;
  flex-direction: column;
}

.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: var(--spacing-4);
}

.form-group label {
  font-weight: var(--font-weight-medium);
  color: var(--color-slate-700);
  margin-bottom: var(--spacing-1);
  font-size: var(--font-size-sm);
}

.form-input,
.form-textarea {
  padding: var(--spacing-2);
  border: 1px solid var(--color-slate-300);
  border-radius: var(--radius-base);
  font-size: var(--font-size-base);
  transition: border-color var(--transition-base) ease;
}

.form-input:focus,
.form-textarea:focus {
  outline: none;
  border-color: var(--color-primary);
  box-shadow: 0 0 0 3px rgba(var(--color-primary-rgb, 37, 99, 235), 0.3);
}

.form-textarea {
  resize: vertical;
  font-family: inherit;
}

/* Validation error styles */
.input-error {
  border-color: #dc2626 !important;
}

.input-error:focus {
  box-shadow: 0 0 0 3px rgba(220, 38, 38, 0.3) !important;
}

.error-message {
  color: #dc2626;
  font-size: var(--font-size-sm);
  margin-top: var(--spacing-1);
}

.form-actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--spacing-3);
  margin-top: var(--spacing-4);
  padding-top: var(--spacing-4);
  border-top: 1px solid var(--color-slate-200);
}

.btn-cancel,
.btn-save {
  padding: var(--spacing-2) var(--spacing-4);
  border-radius: var(--radius-base);
  font-weight: var(--font-weight-medium);
  cursor: pointer;
  transition: all var(--transition-base) ease;
}

.btn-cancel {
  background: transparent;
  color: var(--color-slate-600);
  border: 1px solid var(--color-slate-300);
}

.btn-cancel:hover {
  background: var(--color-slate-100);
}

.btn-save {
  background: var(--color-primary);
  color: white;
  border: none;
}

.btn-save:hover:not(:disabled) {
  background: var(--color-primary-dark, #1e40af);
  transform: translateY(-2px);
  box-shadow: var(--elevation-md);
}

.btn-cancel:disabled,
.btn-save:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  transform: none;
  box-shadow: none;
}

/* Responsive */
@media (max-width: 640px) {
  .form-row {
    grid-template-columns: 1fr;
  }
}

/* Dark Mode */
[data-theme='dark'] .page-title {
  color: var(--text-primary, #f8fafc);
}

[data-theme='dark'] .companies-grid {
  background: var(--bg-secondary, #1e293b);
  border-color: var(--border-primary, #334155);
}

[data-theme='dark'] .loading-state,
[data-theme='dark'] .empty-state {
  color: var(--text-secondary, #cbd5e1);
}

[data-theme='dark'] .company-card {
  background: var(--bg-tertiary, #334155);
  border-color: var(--border-primary, #475569);
}

[data-theme='dark'] .company-card:hover {
  border-color: var(--primary-400, #60a5fa);
}

[data-theme='dark'] .company-name {
  color: var(--text-primary, #f8fafc);
}

[data-theme='dark'] .company-title {
  color: var(--primary-400, #60a5fa);
}

[data-theme='dark'] .company-duration,
[data-theme='dark'] .company-location {
  color: var(--text-tertiary, #94a3b8);
}

[data-theme='dark'] .company-description {
  color: var(--text-secondary, #cbd5e1);
}

[data-theme='dark'] .form-group label {
  color: var(--text-secondary, #cbd5e1);
}

[data-theme='dark'] .form-input,
[data-theme='dark'] .form-textarea {
  background: var(--bg-tertiary, #334155);
  border-color: var(--border-primary, #475569);
  color: var(--text-primary, #f8fafc);
}

[data-theme='dark'] .form-input:focus,
[data-theme='dark'] .form-textarea:focus {
  border-color: var(--primary-400, #60a5fa);
  box-shadow: 0 0 0 3px rgba(96, 165, 250, 0.4);
}

[data-theme='dark'] .input-error {
  border-color: #f87171 !important;
}

[data-theme='dark'] .input-error:focus {
  box-shadow: 0 0 0 3px rgba(248, 113, 113, 0.3) !important;
}

[data-theme='dark'] .error-message {
  color: #f87171;
}

[data-theme='dark'] .form-actions {
  border-top-color: var(--border-primary, #475569);
}

[data-theme='dark'] .btn-cancel {
  color: var(--text-secondary, #cbd5e1);
  border-color: var(--border-primary, #475569);
}

[data-theme='dark'] .btn-cancel:hover {
  background: var(--bg-tertiary, #334155);
}

[data-theme='dark'] .btn-save {
  background: var(--primary-600, #2563eb);
  color: white;
}

[data-theme='dark'] .btn-save:hover {
  background: var(--primary-500, #3b82f6);
}
</style>
