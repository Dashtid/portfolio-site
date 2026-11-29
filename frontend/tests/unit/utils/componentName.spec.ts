import { describe, it, expect } from 'vitest'
import type { ComponentPublicInstance } from 'vue'
import ErrorBoundary from '@/components/ErrorBoundary.vue'
import { componentNameOf } from '@/utils/componentName'

type NameOptions = { name?: string; __name?: string }

const withOptions = (options: NameOptions): ComponentPublicInstance =>
  ({ $options: options }) as unknown as ComponentPublicInstance

describe('componentNameOf', () => {
  it('returns the name option', () => {
    expect(componentNameOf(withOptions({ name: 'NamedView' }))).toBe('NamedView')
  })

  it('returns __name for a component that has no name option', () => {
    expect(componentNameOf(withOptions({ __name: 'ScriptSetupView' }))).toBe('ScriptSetupView')
  })

  it('prefers the name option over __name', () => {
    expect(componentNameOf(withOptions({ name: 'NamedView', __name: 'FileName' }))).toBe(
      'NamedView'
    )
  })

  it('falls back to __name when the name option is empty', () => {
    expect(componentNameOf(withOptions({ name: '', __name: 'FileName' }))).toBe('FileName')
  })

  it('returns undefined for a null instance and for one with neither name', () => {
    expect(componentNameOf(null)).toBeUndefined()
    expect(componentNameOf(withOptions({}))).toBeUndefined()
    expect(componentNameOf({} as unknown as ComponentPublicInstance)).toBeUndefined()
  })

  it('reads the __name the SFC compiler gives a <script setup> file', () => {
    // ErrorBoundary.vue is a <script setup> SFC with no name option.
    const compiled = ErrorBoundary as NameOptions
    expect(compiled.name).toBeUndefined()
    expect(componentNameOf(withOptions(compiled))).toBe('ErrorBoundary')
  })
})
