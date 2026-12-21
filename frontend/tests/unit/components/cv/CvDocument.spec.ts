import { describe, it, expect, beforeEach, afterEach } from 'vitest'
import { mount, type VueWrapper } from '@vue/test-utils'
import CvDocument from '@/components/cv/CvDocument.vue'
import type { CvResume } from '@/types/cv'

// CvDocument is the presentational, print-ready CV used by the admin export
// page. It is pure — a `resume` prop in, DOM out — so it is exercised
// directly here.

const fullResume = (): CvResume => ({
  basics: {
    name: 'David Dashti',
    label: 'Product & Application Security Engineer',
    email: 'me@example.com',
    phone: '+46 70 000 00 00',
    url: 'https://dashti.se',
    summary: 'Security engineer for regulated medical software.',
    focus: 'Cloud & CI/CD security.',
    personalNumber: '900101-0000',
    location: { city: 'Stockholm', region: 'Stockholm', countryCode: 'SE' },
    profiles: [
      { network: 'LinkedIn', url: 'https://www.linkedin.com/in/david-dashti/' },
      { network: 'GitHub', url: 'https://github.com/Dashtid' }
    ]
  },
  work: [
    {
      name: 'Hermes Medical Solutions',
      position: 'QA/RA & Security Specialist',
      location: 'Stockholm',
      startDate: '2024-05',
      endDate: '',
      highlights: ['Threat modeling', 'SBOM-based SCA']
    }
  ],
  education: [
    {
      institution: 'KTH',
      studyType: 'M.Sc.',
      area: 'Biomedical Engineering',
      startDate: '2018-08',
      endDate: '',
      courses: ['Thesis: process modelling'],
      url: 'https://example.com/utbildningsbevis-226768'
    },
    // The two course rows as the export emits them (is_certification false):
    // under education, newest first, each with a verification link. The 2026
    // course has no field of study, so its area is empty.
    {
      institution: 'Företagsuniversitetet',
      studyType: 'Management and Coordination of Information and Cyber Security (Course)',
      area: '',
      location: 'Stockholm, Sweden',
      startDate: '2026-08',
      endDate: '2026-12',
      courses: [
        'Sixteen-week YH course at half pace (40 YH credits) in leading and coordinating ' +
          'information and cyber security.'
      ],
      url: 'https://foretagsuniversitetet-yh.trueoriginal.com/utbildningsbevis-226768-datacourse-select-title-4437/?lang=en'
    },
    {
      institution: 'Företagsuniversitetet',
      studyType: 'Cybersecurity Fundamentals (Course)',
      area: 'Information Security',
      location: 'Stockholm, Sweden',
      startDate: '2024-10',
      endDate: '2024-12',
      courses: ['Eight-week YH course covering the threat landscape and cyber kill chain.'],
      url: 'https://foretagsuniversitetet-yh.trueoriginal.com/utbildningsbevis-226768-datacourse-select-title-4436/?ref=linkedin-profile&lang=en'
    }
  ],
  certificates: [
    { name: 'Security+', issuer: 'CompTIA', date: '2026-01', url: 'https://www.credly.com/x' }
  ],
  skills: [{ name: 'Security Engineering', keywords: ['AppSec', 'Threat Modeling'] }],
  languages: [
    { language: 'Swedish', fluency: 'Native' },
    { language: 'English', fluency: 'Fluent' }
  ],
  other: ['B-körkort (category B driving licence)']
})

const emptyResume = (): CvResume => ({
  basics: {
    name: 'David Dashti',
    label: '',
    email: '',
    phone: '',
    url: '',
    summary: '',
    location: { city: '', region: '', countryCode: '' },
    profiles: []
  },
  work: [],
  education: [],
  certificates: [],
  skills: [],
  languages: []
})

describe('CvDocument', () => {
  // Track and unmount every wrapper: CvDocument attaches window
  // beforeprint/afterprint listeners in onMounted and removes them in
  // onUnmounted. Leaving instances mounted would leak listeners across tests
  // and corrupt the theme-force assertions.
  let wrappers: VueWrapper[] = []
  const make = (resume: CvResume): VueWrapper => {
    const wrapper = mount(CvDocument, { props: { resume } })
    wrappers.push(wrapper)
    return wrapper
  }

  beforeEach(() => {
    document.documentElement.removeAttribute('data-theme')
  })

  afterEach(() => {
    wrappers.forEach(w => w.unmount())
    wrappers = []
  })

  it('renders identity, summary, focus and location', () => {
    const wrapper = make(fullResume())
    const text = wrapper.text()
    expect(text).toContain('David Dashti')
    expect(text).toContain('Product & Application Security Engineer')
    expect(text).toContain('Security engineer for regulated medical software.')
    expect(text).toContain('Current focus')
    expect(text).toContain('Cloud & CI/CD security.')
    // Intl.DisplayNames expands the stored ISO code — "SE" is data, not prose.
    expect(text).toContain('Stockholm, Sweden')
  })

  it('strips the protocol from the displayed URL', () => {
    const wrapper = make(fullResume())
    expect(wrapper.text()).toContain('dashti.se')
    expect(wrapper.text()).not.toContain('https://dashti.se')
  })

  it('renders profiles and private contact as plain text — never as anchors', () => {
    // A printed document has nothing to click: the LinkedIn/GitHub/site lines
    // stay but carry no hyperlink. The bare-text form drops protocol and www.
    const wrapper = make(fullResume())
    expect(wrapper.findAll('a')).toHaveLength(0)
    const text = wrapper.text()
    expect(text).toContain('linkedin.com/in/david-dashti')
    expect(text).toContain('github.com/Dashtid')
    expect(text).toContain('me@example.com')
    expect(text).toContain('+46 70 000 00 00')
    expect(text).toContain('900101-0000')
  })

  it('omits the private-contact line when email/phone/personnummer are all blank', () => {
    const wrapper = make(emptyResume())
    expect(wrapper.text()).not.toContain('@')
  })

  it('shows "present" for an open-ended role and an in-progress degree', () => {
    const wrapper = make(fullResume())
    // Numeric MM/YYYY with a lowercase "present", matching the reference CV:
    // "May 2024" wasted the narrow meta column and wrapped.
    expect(wrapper.text()).toContain('05/2024 – present')
    expect(wrapper.text().match(/present/g)?.length).toBe(2)
  })

  it('formats year-only dates without a month', () => {
    const resume = fullResume()
    resume.work[0].startDate = '2024'
    const wrapper = make(resume)
    expect(wrapper.text()).toContain('2024')
  })

  it('renders skills, education courses, certificates and languages', () => {
    const wrapper = make(fullResume())
    const text = wrapper.text()
    expect(text).toContain('AppSec')
    expect(text).toContain('Thesis: process modelling')
    expect(text).toContain('Security+')
    expect(text).toContain('Cybersecurity Fundamentals')
    expect(text).toContain('Swedish (Native)')
    expect(text).toContain('English (Fluent)')
  })

  it('renders a course under Education, never under Certificates', () => {
    const wrapper = make(fullResume())
    const section = (title: string) =>
      wrapper.findAll('section').find(s => s.find('h2').exists() && s.find('h2').text() === title)!
    // No field of study: the course name alone; the school on the line below.
    const [, course, earlierCourse] = section('Education').findAll('article')
    expect(course.find('h3').text()).toBe(
      'Management and Coordination of Information and Cyber Security (Course)'
    )
    expect(course.find('.cv-entry-org').text()).toBe('Företagsuniversitetet')
    expect(course.find('.cv-meta').text()).toContain('08/2026 – 12/2026')
    expect(course.find('.cv-meta').text()).toContain('Stockholm, Sweden')
    expect(course.find('.cv-prose--entry').text()).toMatch(/^Sixteen-week YH course at half pace/)
    // With a field of study, the field comes first, then the course name.
    expect(earlierCourse.find('h3').text()).toBe(
      'Information Security | Cybersecurity Fundamentals (Course)'
    )

    const certificates = section('Certificates').text()
    expect(certificates).toContain('Security+')
    expect(certificates).not.toContain('Course')
    expect(certificates).not.toContain('Företagsuniversitetet')
  })

  it('never prints credential or course URLs', () => {
    // Issuer + name + date is how a certificate reads on paper; the long
    // Credly/trueoriginal strings were the ugliest lines in the reference CV.
    // The URLs stay in the data (the admin JSON download keeps them) but the
    // document renders none of them.
    const wrapper = make(fullResume())
    expect(wrapper.text()).not.toContain('credly')
    expect(wrapper.text()).not.toContain('utbildningsbevis')
    expect(wrapper.findAll('a')).toHaveLength(0)
  })

  it('renders the headshot only when one is set, and never as a remote URL', () => {
    const withPhoto = fullResume()
    withPhoto.basics.image = 'data:image/jpeg;base64,AAAA'
    expect(make(withPhoto).find('img.cv-photo').attributes('src')).toBe(
      'data:image/jpeg;base64,AAAA'
    )
    // Absent by default — a CV without a photo is the norm outside the Nordics.
    expect(make(fullResume()).find('img.cv-photo').exists()).toBe(false)
  })

  it('gives every bullet a real list marker', () => {
    // Markers were background-coloured spans, which Chrome drops when
    // printing: they came out white, i.e. invisible, in the PDF.
    const wrapper = make(fullResume())
    const items = wrapper.findAll('.cv-bullets li')
    expect(items).toHaveLength(2)
    expect(wrapper.find('.cv-bullets').element.tagName).toBe('UL')
  })

  it('renders Other (Övrigt) as the LAST section, separate from Certificates', () => {
    const wrapper = make(fullResume())
    const headings = wrapper.findAll('h2').map(h => h.text())
    // Logistics items render at the bottom of the CV and never as a
    // credential.
    expect(headings[headings.length - 1]).toBe('Other')
    expect(wrapper.text()).toContain('B-körkort (category B driving licence)')
    const certSection = wrapper
      .findAll('section')
      .find(s => s.find('h2').exists() && s.find('h2').text() === 'Certificates')!
    expect(certSection.text()).not.toContain('körkort')
  })

  it('hides the Other section when the export carries none', () => {
    const wrapper = make(emptyResume())
    expect(wrapper.findAll('h2').map(h => h.text())).not.toContain('Other')
  })

  it('hides every empty section without error', () => {
    const wrapper = make(emptyResume())
    const headings = wrapper.findAll('h2').map(h => h.text())
    expect(headings).not.toContain('Experience')
    expect(headings).not.toContain('Skills')
    expect(headings).not.toContain('Education')
    expect(headings).not.toContain('Certificates')
    expect(headings).not.toContain('Languages')
  })

  it('stays a white sheet in dark mode without touching the page theme', () => {
    // The document used to swap <html data-theme> around print because its
    // dark: variants would otherwise emit a near-black PDF. It now renders as
    // a white A4 sheet in both themes — a document does not invert — so the
    // theme is left alone and the preview shows exactly what prints.
    document.documentElement.setAttribute('data-theme', 'dark')
    const wrapper = make(fullResume())

    window.dispatchEvent(new Event('beforeprint'))
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')
    window.dispatchEvent(new Event('afterprint'))
    expect(document.documentElement.getAttribute('data-theme')).toBe('dark')

    // No element carries a dark: variant class (checked on classes, not raw
    // HTML — the template's own comment mentions the string).
    const darkVariants = wrapper
      .findAll('*')
      .flatMap(el => el.classes())
      .filter(c => c.startsWith('dark:'))
    expect(darkVariants).toEqual([])
  })
})
