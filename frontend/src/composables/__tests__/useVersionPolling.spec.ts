import { mount } from '@vue/test-utils'
import { ref } from 'vue'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useVersionPolling } from '../useVersionPolling'

function setup(admin = true) {
  const isAdmin = ref(admin)
  const check = vi.fn(async () => {})
  const wrapper = mount({
    setup() {
      useVersionPolling(isAdmin, check)
      return () => null
    }
  })
  return { wrapper, isAdmin, check }
}

describe('useVersionPolling', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible')
  })

  afterEach(() => {
    vi.restoreAllMocks()
    vi.useRealTimers()
  })

  it('does not schedule checks for non-admins', () => {
    const { wrapper } = setup(false)
    expect(vi.getTimerCount()).toBe(0)
    wrapper.unmount()
  })

  it('waits one minute and rechecks visibility and permissions on each tick', async () => {
    const { wrapper, isAdmin, check } = setup()
    await vi.advanceTimersByTimeAsync(59_999)
    expect(check).not.toHaveBeenCalled()
    await vi.advanceTimersByTimeAsync(1)
    expect(check).toHaveBeenCalledTimes(1)
    vi.spyOn(document, 'visibilityState', 'get').mockReturnValueOnce('hidden').mockReturnValue('visible')
    await vi.advanceTimersByTimeAsync(60_000)
    isAdmin.value = false
    await vi.advanceTimersByTimeAsync(60_000)
    expect(check).toHaveBeenCalledTimes(1)
    isAdmin.value = true
    await vi.advanceTimersByTimeAsync(60_000)
    expect(check).toHaveBeenCalledTimes(2)
    wrapper.unmount()
  })

  it('skips overlapping checks and stops even when unmounted mid-request', async () => {
    const { wrapper, check } = setup()
    let finish!: () => void
    check.mockReturnValueOnce(new Promise<void>(resolve => { finish = resolve }))
    await vi.advanceTimersByTimeAsync(120_000)
    expect(check).toHaveBeenCalledTimes(1)
    wrapper.unmount()
    finish()
    await vi.advanceTimersByTimeAsync(120_000)
    expect(check).toHaveBeenCalledTimes(1)
    expect(vi.getTimerCount()).toBe(0)
  })
})
