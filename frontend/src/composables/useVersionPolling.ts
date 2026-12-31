import { onBeforeUnmount, onMounted, type Ref } from 'vue'

// VersionBadge owns the initial fetch; only schedule subsequent checks here.
export function useVersionPolling(isAdmin: Readonly<Ref<boolean>>, check: () => Promise<unknown>) {
  let timer: ReturnType<typeof setInterval> | undefined
  let pending = false

  onMounted(() => {
    if (!isAdmin.value) return
    timer = setInterval(async () => {
      if (pending || !isAdmin.value || document.visibilityState !== 'visible') return
      pending = true
      try {
        await check()
      } finally {
        pending = false
      }
    }, 60_000)
  })

  onBeforeUnmount(() => {
    if (timer !== undefined) clearInterval(timer)
  })
}
