import { describe, it, expect, vi } from 'vitest'
import fs from 'node:fs'
import path from 'node:path'

/**
 * The bucket copy the admin OSS dashboard renders. DONE holds the user's merged
 * PRs with no date window, plus other closed rows from searches limited to
 * DONE_WINDOW_DAYS (backend/app/services/oss_queries.py).
 */

// services/oss.ts builds its service on the api client at import time.
vi.mock('@/api/client', () => ({ default: { get: vi.fn(), post: vi.fn() } }))

import {
  BUCKET_DESCRIPTION,
  BUCKET_EMPTY_MESSAGE,
  BUCKET_LABEL,
  BUCKET_ORDER
} from '@/services/oss'

const REPO_ROOT = path.resolve(__dirname, '../../../..')
const OSS_QUERIES = path.join(REPO_ROOT, 'backend/app/services/oss_queries.py')

/** DONE_WINDOW_DAYS as the backend declares it. */
const doneWindowDays = (): number => {
  const source = fs.readFileSync(OSS_QUERIES, 'utf-8')
  const match = /^DONE_WINDOW_DAYS: int = (\d+)$/m.exec(source)
  expect(match, `DONE_WINDOW_DAYS not found in ${OSS_QUERIES}`).not.toBeNull()
  return Number(match![1])
}

describe('OSS dashboard bucket copy', () => {
  it('gives every bucket a label led by its name, a description and an empty state', () => {
    for (const bucket of BUCKET_ORDER) {
      expect(BUCKET_LABEL[bucket].startsWith(`${bucket} — `), bucket).toBe(true)
      expect(BUCKET_DESCRIPTION[bucket], bucket).not.toBe('')
      expect(BUCKET_EMPTY_MESSAGE[bucket], bucket).not.toBe('')
    }
  })

  it('labels DONE by what it holds, with no date window', () => {
    expect(BUCKET_LABEL.DONE).toBe('DONE — merged & closed')
  })

  it('says merged PRs are all kept and only the other closed rows have a window', () => {
    const days = doneWindowDays()
    expect(BUCKET_DESCRIPTION.DONE).toBe(
      `All your merged PRs, plus issues, PRs and commented threads closed in the last ${days} days.`
    )
    expect(BUCKET_EMPTY_MESSAGE.DONE).toBe(
      `No merged PRs yet, and nothing else closed in the last ${days} days.`
    )
  })
})
