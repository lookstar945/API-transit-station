import { mount, flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ManagedUpdatePanel from '../ManagedUpdatePanel.vue'
import { getUpdateStatus, performUpdate } from '@/api/admin/system'

vi.mock('@/api/admin/system', () => ({ getUpdateStatus: vi.fn(), performUpdate: vi.fn() }))
const locale = vi.hoisted(() => ({ value: 'zh' }))
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key: string) => key, locale }) }))

let wrapper: ReturnType<typeof mount> | undefined

beforeEach(() => { vi.useFakeTimers(); vi.resetAllMocks() })
afterEach(() => { wrapper?.unmount(); wrapper = undefined; vi.useRealTimers() })

describe('Managed release preparation', () => {
  function show(failed_step?: string, state: 'failed' | 'preparing' = 'failed') {
    vi.mocked(getUpdateStatus).mockResolvedValue({ state: 'idle', stage: 'idle' })
    const release = { repository: 'example/gateway', current_revision: '', revision: 'abc',
      preparation: { state, failed_step, official_version: '1.2.3', url: 'https://github.com/example/gateway/actions/runs/1' } }
    wrapper = mount(ManagedUpdatePanel, { props: { hasUpdate: true, release } })
    expect(wrapper.get('button').attributes('disabled')).toBeUndefined()
    expect(wrapper.get('a').attributes('href')).toBe(release.preparation.url)
    return wrapper.text()
  }

  it.each([['zh-CN', 'build', '前端检查或 Docker 镜像构建'], ['en', 'sync', 'integrated with local customizations']])(
    'explains the failed stage in %s', (language, stage, reason) => {
      locale.value = language
      expect(show(stage)).toContain(reason)
    })

  it.each([undefined, 'private-step-details', '__proto__'])('falls back without exposing %s', stage => {
    const text = show(stage)
    expect(text).toContain('managedUpdates.preparation.failed')
    if (stage) expect(text).not.toContain(stage)
  })

  it('ignores stale failure details during a retry', () => {
    locale.value = 'en'
    expect(show('build', 'preparing')).not.toContain('Docker')
  })
})

describe('Managed update completion notifications', () => {
  it('displays historical success without repeatedly refreshing versions on mount', async () => {
    vi.mocked(getUpdateStatus).mockResolvedValue({ id: 'old', state: 'succeeded', stage: 'complete' })
    wrapper = mount(ManagedUpdatePanel, { props: { hasUpdate: false } })
    await flushPromises()
    expect(wrapper.text()).toContain('managedUpdates.stages.complete')
    expect(wrapper.emitted('updated')).toBeUndefined()
    await vi.advanceTimersByTimeAsync(15_000)
    expect(getUpdateStatus).toHaveBeenCalledTimes(2)
    expect(wrapper.emitted('updated')).toBeUndefined()
    wrapper.unmount()
    wrapper = mount(ManagedUpdatePanel, { props: { hasUpdate: false } })
    await flushPromises()
    expect(wrapper.emitted('updated')).toBeUndefined()
  })

  it('refreshes once when a newly submitted update actually completes', async () => {
    vi.mocked(getUpdateStatus).mockResolvedValueOnce({ state: 'idle', stage: 'idle' })
      .mockResolvedValue({ id: 'new', state: 'succeeded', stage: 'complete' })
    vi.mocked(performUpdate).mockResolvedValue({ managed: true, need_restart: false, message: 'accepted',
      job: { id: 'new', state: 'queued', stage: 'queued' } })
    wrapper = mount(ManagedUpdatePanel, { props: { hasUpdate: true } })
    await flushPromises()
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect(wrapper.emitted('updated')).toHaveLength(1)
    await vi.advanceTimersByTimeAsync(30_000)
    expect(wrapper.emitted('updated')).toHaveLength(1)
  })
})
