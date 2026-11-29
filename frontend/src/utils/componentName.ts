import type { ComponentPublicInstance } from 'vue'

type NamedInstance = { $options?: { name?: string; __name?: string } } | null

/**
 * The componentName an error report carries: the component's name option,
 * else the __name that Vue's SFC compiler sets from the file name on a
 * <script setup> component, which has no name option. Vue's own
 * getComponentName, which names components in its warnings, uses the same
 * order.
 */
export const componentNameOf = (instance: ComponentPublicInstance | null): string | undefined => {
  const options = (instance as NamedInstance)?.$options
  return options?.name || options?.__name
}
