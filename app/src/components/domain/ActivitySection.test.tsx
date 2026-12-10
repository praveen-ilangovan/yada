// The live activity's heading: its steps and how long this run has taken so far, counted up from when it began, as
// recorded; nothing counted before that is known.
import { act, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { clock } from '@/components/domain/analysisFormat'

import { ActivitySection } from './ActivitySection'

afterEach(() => vi.useRealTimers())

const step = (position: number, text: string) => ({ position, kind: 'tool' as const, text, failed: false, structured: null })

describe('a run being analysed', () => {
  it('counts up from when the run began, each second, beside its steps', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date('2026-12-10T10:00:38Z'))
    render(<ActivitySection activity={[step(1, 'Listed the collection’s documents.')]} runStartedAt="2026-12-10T10:00:00Z" />)

    expect(screen.getByRole('button')).toHaveTextContent('Analysing · 1 step · 00:38')
    act(() => vi.advanceTimersByTime(2000))
    expect(screen.getByRole('button')).toHaveTextContent('00:40')
  })

  it('counts nothing before the run’s start is known, and says nothing in place of steps not yet taken', () => {
    render(<ActivitySection activity={[]} runStartedAt={null} />)

    expect(screen.getByRole('button')).toHaveTextContent(/^Analysing$/)
    expect(screen.queryByText(/Nothing yet/)).toBeNull()
  })
})

describe('what the run is doing now', () => {
  const phase = (kind: 'model' | 'curating' | 'tool', more: object = {}) => ({ kind, since: '2026-12-10T10:00:00Z', action: null, query: null, page: null, ...more })

  it('is said beneath the steps, as its job records it', () => {
    const { rerender } = render(<ActivitySection activity={[step(1, 'Listed the collection’s documents.')]} phase={phase('model')} />)
    const list = screen.getByRole('list')

    expect(list.lastElementChild).toBe(screen.getByRole('status')) // beneath the completed steps
    expect(list).toHaveTextContent('Listed the collection’s documents.' + 'Waiting for the analyser…')
    rerender(<ActivitySection activity={[step(1, 'x')]} phase={phase('tool', { action: 'search_passages', query: 'Construct' })} />)
    expect(screen.getByRole('status')).toHaveTextContent('Searching passages “Construct”…')
    rerender(<ActivitySection activity={[step(1, 'x')]} phase={phase('curating')} />)
    expect(screen.getByRole('status')).toHaveTextContent('Curating the context…')
  })

  it('is not said when no phase is recorded: nothing is inferred', () => {
    render(<ActivitySection activity={[step(1, 'x')]} phase={null} />)

    expect(screen.queryByRole('status')).toBeNull()
  })
})

describe('a running clock', () => {
  it('reads as minutes and seconds, and hours once there are any', () => {
    expect(clock(38)).toBe('00:38')
    expect(clock(724)).toBe('12:04')
    expect(clock(3729)).toBe('1:02:09')
    expect(clock(-3)).toBe('00:00') // a clock slightly behind the server's
  })
})
