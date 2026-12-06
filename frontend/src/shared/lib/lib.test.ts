import { describe, expect, it } from 'vitest'

import { deepMerge } from '@/shared/i18n'

import { camelize, query } from './camelize'
import { formatDuration, minutesSince, timeAgo } from './format'

describe('shared helpers', () => {
  it('camelizes nested API payloads', () => {
    expect(camelize({ full_name: 'A', last_run: { passed_count: 1 }, items: [{ is_active: true }] })).toEqual({
      fullName: 'A', lastRun: { passedCount: 1 }, items: [{ isActive: true }],
    })
  })

  it('builds query strings without empty values', () => {
    expect(query({ search: 'a b', tag: '', mine: true, offset: 0, x: undefined })).toBe('?search=a+b&mine=1&offset=0')
    expect(query({ a: '' })).toBe('')
  })

  it('formats durations and relative times', () => {
    expect(formatDuration(42)).toBe('42 s')
    expect(formatDuration(600)).toBe('10 min')
    expect(formatDuration(3720)).toBe('1 h 02')
    const now = Date.parse('2026-01-01T10:00:00Z')
    expect(timeAgo('2026-01-01T09:55:00Z', 'fr', now)).toBe('il y a 5 minutes')
    expect(timeAgo(null, 'fr')).toBeNull()
    expect(minutesSince('2026-01-01T09:30:00Z', now)).toBe(30)
  })

  it('merges translation trees', () => {
    expect(deepMerge({ a: { b: '1', c: '2' } }, { a: { c: '3', d: '4' }, e: '5' })).toEqual({ a: { b: '1', c: '3', d: '4' }, e: '5' })
  })
})
