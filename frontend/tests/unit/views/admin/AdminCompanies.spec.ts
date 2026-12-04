import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, VueWrapper, flushPromises } from '@vue/test-utils'
import AdminCompanies from '@/views/admin/AdminCompanies.vue'
import apiClient from '@/api/client'

// Mock the API client
vi.mock('@/api/client', () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    put: vi.fn(),
    delete: vi.fn()
  }
}))

// Mock useToast composable (component uses toast, not window.alert)
const mockToast = {
  success: vi.fn(),
  error: vi.fn(),
  info: vi.fn(),
  warning: vi.fn()
}
vi.mock('@/composables/useToast', () => ({
  useToast: () => mockToast
}))

// Mock window.confirm
const mockConfirm = vi.fn()
window.confirm = mockConfirm

describe('AdminCompanies', () => {
  const mockCompanies = [
    {
      id: '1',
      name: 'Company A',
      title: 'Senior Developer',
      start_date: '2020-01-15',
      end_date: '2022-06-30',
      location: 'Stockholm, Sweden',
      description: 'Worked on various projects',
      website: 'https://company-a.example.com',
      detailed_description: 'First paragraph.\n\nSecond paragraph.',
      responsibilities: ['Build the API', 'Review code'],
      outcomes: ['Halved the release time'],
      technologies: ['Python', 'FastAPI'],
      order_index: 1
    },
    {
      id: '2',
      name: 'Company B',
      title: 'Tech Lead',
      start_date: '2022-07-01',
      end_date: null,
      location: 'Remote',
      description: 'Leading a team',
      technologies: ['Vue.js', 'TypeScript'],
      order_index: 2
    }
  ]

  const createWrapper = (): VueWrapper => {
    return mount(AdminCompanies, {
      global: {
        stubs: {
          teleport: true
        }
      }
    })
  }

  beforeEach(() => {
    vi.clearAllMocks()
    // Reset toast mocks
    mockToast.success.mockClear()
    mockToast.error.mockClear()
    mockToast.info.mockClear()
    mockToast.warning.mockClear()
    vi.mocked(apiClient.get).mockResolvedValue({ data: mockCompanies })
  })

  describe('Rendering', () => {
    it('should render the admin companies container', async () => {
      const wrapper = createWrapper()
      await flushPromises()

      expect(wrapper.find('.admin-companies').exists()).toBe(true)
    })

    it('should display the page header with title and add button', async () => {
      const wrapper = createWrapper()
      await flushPromises()

      expect(wrapper.find('.page-header').exists()).toBe(true)
      expect(wrapper.find('.page-title').text()).toBe('Manage Experience')
      expect(wrapper.find('.add-button').exists()).toBe(true)
      expect(wrapper.find('.add-button').text()).toContain('Add Company')
    })

    it('should display loading state while fetching', async () => {
      // Create a promise that never resolves to keep loading state
      vi.mocked(apiClient.get).mockImplementation(() => new Promise(() => {}))

      const wrapper = createWrapper()
      // Need to wait for nextTick to let Vue render the loading state
      await wrapper.vm.$nextTick()

      expect(wrapper.find('.loading-state').exists()).toBe(true)
      expect(wrapper.find('.loading-state').text()).toContain('Loading companies')
    })

    it('should display empty state when no companies', async () => {
      vi.mocked(apiClient.get).mockResolvedValue({ data: [] })

      const wrapper = createWrapper()
      await flushPromises()

      expect(wrapper.find('.empty-state').exists()).toBe(true)
      expect(wrapper.find('.empty-state').text()).toContain('No companies added yet')
    })

    it('should display company cards when data is loaded', async () => {
      const wrapper = createWrapper()
      await flushPromises()

      const companyCards = wrapper.findAll('.company-card')
      expect(companyCards.length).toBe(2)
    })

    it('should display company information correctly', async () => {
      const wrapper = createWrapper()
      await flushPromises()

      const firstCard = wrapper.findAll('.company-card')[0]
      expect(firstCard.find('.company-name').text()).toBe('Company A')
      expect(firstCard.find('.company-title').text()).toBe('Senior Developer')
      expect(firstCard.find('.company-location').text()).toBe('Stockholm, Sweden')
      expect(firstCard.find('.company-description').text()).toBe('Worked on various projects')
    })

    it('should format dates correctly', async () => {
      const wrapper = createWrapper()
      await flushPromises()

      const firstCard = wrapper.findAll('.company-card')[0]
      const duration = firstCard.find('.company-duration').text()
      expect(duration).toContain('Jan 2020')
      expect(duration).toContain('Jun 2022')
    })

    it('should display "Present" for current positions', async () => {
      const wrapper = createWrapper()
      await flushPromises()

      const secondCard = wrapper.findAll('.company-card')[1]
      const duration = secondCard.find('.company-duration').text()
      expect(duration).toContain('Present')
    })

    it('should render edit and delete buttons for each company', async () => {
      const wrapper = createWrapper()
      await flushPromises()

      const firstCard = wrapper.findAll('.company-card')[0]
      expect(firstCard.find('.edit-btn').exists()).toBe(true)
      expect(firstCard.find('.delete-btn').exists()).toBe(true)
    })
  })

  describe('Add Form', () => {
    it('should show modal when add button is clicked', async () => {
      const wrapper = createWrapper()
      await flushPromises()

      expect(wrapper.find('.modal-overlay').exists()).toBe(false)

      await wrapper.find('.add-button').trigger('click')

      expect(wrapper.find('.modal-overlay').exists()).toBe(true)
      expect(wrapper.find('.modal-title').text()).toBe('Add New Company')
    })

    it('should render all form fields', async () => {
      const wrapper = createWrapper()
      await flushPromises()
      await wrapper.find('.add-button').trigger('click')

      expect(wrapper.find('#name').exists()).toBe(true)
      expect(wrapper.find('#title').exists()).toBe(true)
      expect(wrapper.find('#start_date').exists()).toBe(true)
      expect(wrapper.find('#end_date').exists()).toBe(true)
      expect(wrapper.find('#location').exists()).toBe(true)
      expect(wrapper.find('#description').exists()).toBe(true)
      expect(wrapper.find('#website').exists()).toBe(true)
      expect(wrapper.find('#detailed_description').exists()).toBe(true)
      expect(wrapper.find('#responsibilities').exists()).toBe(true)
      expect(wrapper.find('#outcomes').exists()).toBe(true)
      expect(wrapper.find('#technologies').exists()).toBe(true)
      expect(wrapper.find('#order_index').exists()).toBe(true)
    })

    it('should close modal when cancel button is clicked', async () => {
      const wrapper = createWrapper()
      await flushPromises()
      await wrapper.find('.add-button').trigger('click')

      expect(wrapper.find('.modal-overlay').exists()).toBe(true)

      await wrapper.find('.btn-cancel').trigger('click')

      expect(wrapper.find('.modal-overlay').exists()).toBe(false)
    })

    it('should close modal when clicking overlay', async () => {
      const wrapper = createWrapper()
      await flushPromises()
      await wrapper.find('.add-button').trigger('click')

      await wrapper.find('.modal-overlay').trigger('click')

      expect(wrapper.find('.modal-overlay').exists()).toBe(false)
    })

    it('should close modal when pressing Escape', async () => {
      // Guards the parent <-> AdminFormModal contract: escape on the overlay
      // emits @close, parent's closeForm runs, overlay tears down.
      const wrapper = createWrapper()
      await flushPromises()
      await wrapper.find('.add-button').trigger('click')
      expect(wrapper.find('.modal-overlay').exists()).toBe(true)

      await wrapper.find('.modal-overlay').trigger('keydown.escape')

      expect(wrapper.find('.modal-overlay').exists()).toBe(false)
    })

    it('does NOT close modal when clicking inside the form', async () => {
      // @click.self on the overlay must ignore clicks on descendants.
      const wrapper = createWrapper()
      await flushPromises()
      await wrapper.find('.add-button').trigger('click')

      await wrapper.find('.company-form').trigger('click')

      expect(wrapper.find('.modal-overlay').exists()).toBe(true)
    })

    it('should submit new company data', async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: { id: '3' } })

      const wrapper = createWrapper()
      await flushPromises()
      await wrapper.find('.add-button').trigger('click')

      await wrapper.find('#name').setValue('New Company')
      await wrapper.find('#title').setValue('Developer')
      await wrapper.find('#start_date').setValue('2023-01-01')
      await wrapper.find('#location').setValue('Stockholm')
      await wrapper.find('#description').setValue('Test description')
      await wrapper.find('#technologies').setValue('Python, TypeScript')

      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(apiClient.post).toHaveBeenCalledWith(
        '/api/v1/companies',
        expect.objectContaining({
          name: 'New Company',
          title: 'Developer',
          start_date: '2023-01-01',
          location: 'Stockholm'
        })
      )
      expect(mockToast.success).toHaveBeenCalledWith('Company added successfully')
    })

    it('should send an empty website, detailed description and lists as null', async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: { id: '3' } })

      const wrapper = createWrapper()
      await flushPromises()
      await wrapper.find('.add-button').trigger('click')

      await wrapper.find('#name').setValue('New Company')
      await wrapper.find('#title').setValue('Developer')
      await wrapper.find('#start_date').setValue('2023-01-01')
      await wrapper.find('#detailed_description').setValue('  \n  ')
      await wrapper.find('#responsibilities').setValue('\n   \n')

      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(apiClient.post).toHaveBeenCalledWith(
        '/api/v1/companies',
        expect.objectContaining({
          website: null,
          detailed_description: null,
          responsibilities: null,
          outcomes: null
        })
      )
    })
  })

  describe('Edit Form', () => {
    // The fields every save sends, as Company A and Company B store them
    const sentA = {
      name: 'Company A',
      title: 'Senior Developer',
      start_date: '2020-01-15',
      end_date: '2022-06-30',
      location: 'Stockholm, Sweden',
      description: 'Worked on various projects',
      technologies: ['Python', 'FastAPI'],
      order_index: 1
    }
    const sentB = {
      name: 'Company B',
      title: 'Tech Lead',
      start_date: '2022-07-01',
      end_date: null,
      location: 'Remote',
      description: 'Leading a team',
      technologies: ['Vue.js', 'TypeScript'],
      order_index: 2
    }

    it('should show modal with populated data when edit button is clicked', async () => {
      const wrapper = createWrapper()
      await flushPromises()

      const firstCard = wrapper.findAll('.company-card')[0]
      await firstCard.find('.edit-btn').trigger('click')

      expect(wrapper.find('.modal-overlay').exists()).toBe(true)
      expect(wrapper.find('.modal-title').text()).toBe('Edit Company')
      expect((wrapper.find('#name').element as HTMLInputElement).value).toBe('Company A')
      expect((wrapper.find('#title').element as HTMLInputElement).value).toBe('Senior Developer')
    })

    it('should submit updated company data', async () => {
      vi.mocked(apiClient.put).mockResolvedValue({ data: {} })

      const wrapper = createWrapper()
      await flushPromises()

      const firstCard = wrapper.findAll('.company-card')[0]
      await firstCard.find('.edit-btn').trigger('click')

      await wrapper.find('#name').setValue('Updated Company')
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(apiClient.put).toHaveBeenCalledWith(
        '/api/v1/companies/1',
        expect.objectContaining({
          name: 'Updated Company'
        })
      )
      expect(mockToast.success).toHaveBeenCalledWith('Company updated successfully')
    })

    it('should fill website, detailed description, responsibilities and outcomes', async () => {
      const wrapper = createWrapper()
      await flushPromises()

      const firstCard = wrapper.findAll('.company-card')[0]
      await firstCard.find('.edit-btn').trigger('click')

      expect((wrapper.find('#website').element as HTMLInputElement).value).toBe(
        'https://company-a.example.com'
      )
      expect((wrapper.find('#detailed_description').element as HTMLTextAreaElement).value).toBe(
        'First paragraph.\n\nSecond paragraph.'
      )
      expect((wrapper.find('#responsibilities').element as HTMLTextAreaElement).value).toBe(
        'Build the API\nReview code'
      )
      expect((wrapper.find('#outcomes').element as HTMLTextAreaElement).value).toBe(
        'Halved the release time'
      )
    })

    it('should read list fields stored as a JSON string, one item per line', async () => {
      vi.mocked(apiClient.get).mockResolvedValue({
        data: [
          {
            ...mockCompanies[1],
            responsibilities: '["Lead the team", "Hire engineers"]',
            outcomes: 'not json'
          }
        ]
      })

      const wrapper = createWrapper()
      await flushPromises()

      await wrapper.find('.company-card').find('.edit-btn').trigger('click')

      expect((wrapper.find('#responsibilities').element as HTMLTextAreaElement).value).toBe(
        'Lead the team\nHire engineers'
      )
      expect((wrapper.find('#outcomes').element as HTMLTextAreaElement).value).toBe('')
      expect((wrapper.find('#website').element as HTMLInputElement).value).toBe('')
      expect((wrapper.find('#detailed_description').element as HTMLTextAreaElement).value).toBe('')
    })

    it('should send only the changed text fields, Markdown as typed and one item per line', async () => {
      vi.mocked(apiClient.put).mockResolvedValue({ data: {} })

      const wrapper = createWrapper()
      await flushPromises()

      const firstCard = wrapper.findAll('.company-card')[0]
      await firstCard.find('.edit-btn').trigger('click')
      await wrapper.find('#website').setValue('https://example.com')
      await wrapper.find('#detailed_description').setValue('  - First point\n  - Second point\n')
      await wrapper.find('#responsibilities').setValue('  Build the API  \n\nReview code\n   ')
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(apiClient.put).toHaveBeenCalledWith('/api/v1/companies/1', {
        ...sentA,
        website: 'https://example.com',
        detailed_description: '  - First point\n  - Second point\n',
        responsibilities: ['Build the API', 'Review code']
      })
    })

    it.each([
      [
        'filled, with CRLF Markdown',
        {
          ...mockCompanies[0],
          detailed_description: 'First paragraph.\r\n\r\nSecond paragraph.\n'
        },
        sentA
      ],
      [
        'whose list items hold a newline, padding or nothing',
        {
          ...mockCompanies[0],
          responsibilities: ['Line one\nstill item one', '  padded  ', '', 'Last']
        },
        sentA
      ],
      ['without them', mockCompanies[1], sentB],
      [
        'with them null',
        {
          ...mockCompanies[1],
          website: null,
          detailed_description: null,
          responsibilities: null,
          outcomes: null
        },
        sentB
      ],
      [
        'with them empty',
        {
          ...mockCompanies[1],
          website: '',
          detailed_description: '',
          responsibilities: [],
          outcomes: []
        },
        sentB
      ]
    ])(
      'should leave the text fields out of an untouched save of a company %s',
      async (_name, company, sent) => {
        vi.mocked(apiClient.get).mockResolvedValue({ data: [company] })
        vi.mocked(apiClient.put).mockResolvedValue({ data: {} })

        const wrapper = createWrapper()
        await flushPromises()

        await wrapper.find('.company-card').find('.edit-btn').trigger('click')
        await wrapper.find('.company-form').trigger('submit')
        await flushPromises()

        expect(apiClient.put).toHaveBeenCalledWith(`/api/v1/companies/${company.id}`, sent)
      }
    )

    it('should clear the new fields when the form closes', async () => {
      const wrapper = createWrapper()
      await flushPromises()

      const firstCard = wrapper.findAll('.company-card')[0]
      await firstCard.find('.edit-btn').trigger('click')
      await wrapper.find('.btn-cancel').trigger('click')
      await wrapper.find('.add-button').trigger('click')

      expect((wrapper.find('#website').element as HTMLInputElement).value).toBe('')
      expect((wrapper.find('#detailed_description').element as HTMLTextAreaElement).value).toBe('')
      expect((wrapper.find('#responsibilities').element as HTMLTextAreaElement).value).toBe('')
      expect((wrapper.find('#outcomes').element as HTMLTextAreaElement).value).toBe('')
    })
  })

  describe('Validation', () => {
    const openAddFormWithRequiredFields = async (): Promise<VueWrapper> => {
      const wrapper = createWrapper()
      await flushPromises()
      await wrapper.find('.add-button').trigger('click')
      await wrapper.find('#name').setValue('New Company')
      await wrapper.find('#title').setValue('Developer')
      await wrapper.find('#start_date').setValue('2023-01-01')
      return wrapper
    }

    const lines = (count: number, length: number): string =>
      Array.from({ length: count }, (_, i) => `${i}`.padEnd(length, 'x')).join('\n')

    it('should block save for a website that does not start with http:// or https://', async () => {
      const wrapper = await openAddFormWithRequiredFields()
      await wrapper.find('#website').setValue('ftp://example.com')
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(wrapper.find('#website-error').text()).toBe(
        'Website must start with http:// or https://'
      )
      expect(wrapper.find('#website').attributes('aria-invalid')).toBe('true')
      expect(wrapper.find('#website').attributes('aria-describedby')).toBe('website-error')
      expect(apiClient.post).not.toHaveBeenCalled()
    })

    it('should block save for a website that starts with two slashes', async () => {
      const wrapper = await openAddFormWithRequiredFields()
      await wrapper.find('#website').setValue('//example.com')
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(wrapper.find('#website-error').exists()).toBe(true)
      expect(apiClient.post).not.toHaveBeenCalled()
    })

    it('should block save for a website that is a relative path', async () => {
      const wrapper = await openAddFormWithRequiredFields()
      await wrapper.find('#website').setValue('/about')
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(wrapper.find('#website-error').exists()).toBe(true)
      expect(apiClient.post).not.toHaveBeenCalled()
    })

    it('should send an https website unchanged', async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: { id: '3' } })

      const wrapper = await openAddFormWithRequiredFields()
      await wrapper.find('#website').setValue('https://softpromedical.com')
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(apiClient.post).toHaveBeenCalledWith(
        '/api/v1/companies',
        expect.objectContaining({ website: 'https://softpromedical.com' })
      )
    })

    it('should block save for more than 50 responsibilities', async () => {
      const wrapper = await openAddFormWithRequiredFields()
      await wrapper.find('#responsibilities').setValue(lines(51, 10))
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(wrapper.find('#responsibilities-error').text()).toBe(
        'Responsibilities must be 50 lines or fewer'
      )
      expect(apiClient.post).not.toHaveBeenCalled()
    })

    it('should block save for a responsibility over 200 characters', async () => {
      const wrapper = await openAddFormWithRequiredFields()
      await wrapper.find('#responsibilities').setValue(`Short line\n${'x'.repeat(201)}`)
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(wrapper.find('#responsibilities-error').text()).toBe(
        'Each responsibility must be 200 characters or less'
      )
      expect(apiClient.post).not.toHaveBeenCalled()
    })

    it('should block save for more than 50 outcomes', async () => {
      const wrapper = await openAddFormWithRequiredFields()
      await wrapper.find('#outcomes').setValue(lines(51, 10))
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(wrapper.find('#outcomes-error').text()).toBe('Outcomes must be 50 lines or fewer')
      expect(apiClient.post).not.toHaveBeenCalled()
    })

    it('should block save for an outcome over 200 characters', async () => {
      const wrapper = await openAddFormWithRequiredFields()
      await wrapper.find('#outcomes').setValue('x'.repeat(201))
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(wrapper.find('#outcomes-error').text()).toBe(
        'Each outcome must be 200 characters or less'
      )
      expect(apiClient.post).not.toHaveBeenCalled()
    })

    it('should accept 50 lines of 200 characters, not counting blank lines', async () => {
      vi.mocked(apiClient.post).mockResolvedValue({ data: { id: '3' } })

      const wrapper = await openAddFormWithRequiredFields()
      await wrapper.find('#responsibilities').setValue(`${lines(50, 200)}\n\n`)
      await wrapper.find('#outcomes').setValue(lines(50, 200))
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(wrapper.find('.error-message').exists()).toBe(false)
      const payload = vi.mocked(apiClient.post).mock.calls[0][1] as Record<string, string[]>
      expect(payload.responsibilities).toHaveLength(50)
      expect(payload.outcomes).toHaveLength(50)
    })
  })

  describe('Delete Company', () => {
    it('should show confirmation dialog before deleting', async () => {
      mockConfirm.mockReturnValue(false)

      const wrapper = createWrapper()
      await flushPromises()

      const firstCard = wrapper.findAll('.company-card')[0]
      await firstCard.find('.delete-btn').trigger('click')

      expect(mockConfirm).toHaveBeenCalledWith('Are you sure you want to delete this company?')
      expect(apiClient.delete).not.toHaveBeenCalled()
    })

    it('should delete company when confirmed', async () => {
      mockConfirm.mockReturnValue(true)
      vi.mocked(apiClient.delete).mockResolvedValue({})

      const wrapper = createWrapper()
      await flushPromises()

      const firstCard = wrapper.findAll('.company-card')[0]
      await firstCard.find('.delete-btn').trigger('click')
      await flushPromises()

      expect(apiClient.delete).toHaveBeenCalledWith('/api/v1/companies/1')
      expect(mockToast.success).toHaveBeenCalledWith('Company deleted successfully')
    })
  })

  describe('Error Handling', () => {
    it('should show error toast when fetch fails', async () => {
      vi.mocked(apiClient.get).mockRejectedValue(new Error('Network error'))
      const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})

      createWrapper()
      await flushPromises()

      expect(mockToast.error).toHaveBeenCalledWith('Failed to load companies')
      consoleSpy.mockRestore()
    })

    it('should show error toast when save fails', async () => {
      vi.mocked(apiClient.post).mockRejectedValue(new Error('Save failed'))
      const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})

      const wrapper = createWrapper()
      await flushPromises()
      await wrapper.find('.add-button').trigger('click')
      await wrapper.find('#name').setValue('Test')
      await wrapper.find('#title').setValue('Test')
      await wrapper.find('#start_date').setValue('2023-01-01')
      await wrapper.find('.company-form').trigger('submit')
      await flushPromises()

      expect(mockToast.error).toHaveBeenCalledWith('Failed to save company')
      consoleSpy.mockRestore()
    })

    it('should show error toast when delete fails', async () => {
      mockConfirm.mockReturnValue(true)
      vi.mocked(apiClient.delete).mockRejectedValue(new Error('Delete failed'))
      const consoleSpy = vi.spyOn(console, 'error').mockImplementation(() => {})

      const wrapper = createWrapper()
      await flushPromises()

      const firstCard = wrapper.findAll('.company-card')[0]
      await firstCard.find('.delete-btn').trigger('click')
      await flushPromises()

      expect(mockToast.error).toHaveBeenCalledWith('Failed to delete company')
      consoleSpy.mockRestore()
    })
  })

  describe('Lifecycle', () => {
    it('should fetch companies on mount', async () => {
      createWrapper()
      await flushPromises()

      expect(apiClient.get).toHaveBeenCalledWith('/api/v1/companies')
    })

    it('should refetch companies after successful operations', async () => {
      mockConfirm.mockReturnValue(true)
      vi.mocked(apiClient.delete).mockResolvedValue({})

      const wrapper = createWrapper()
      await flushPromises()

      // Clear the initial call count
      vi.mocked(apiClient.get).mockClear()

      const firstCard = wrapper.findAll('.company-card')[0]
      await firstCard.find('.delete-btn').trigger('click')
      await flushPromises()

      // Should refetch after delete
      expect(apiClient.get).toHaveBeenCalledWith('/api/v1/companies')
    })
  })
})
