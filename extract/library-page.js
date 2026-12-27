;(() => {
  if (self !== top || !isSecureContext) return
  const origin = location.origin
  const send = (op, args = {}) => chrome.runtime.sendMessage({ type: 'MT_LIBRARY', origin, op, ...args })
  let timer, attempts = 0
  async function connect() {
    if (document.querySelector('#manga_api_keys') && document.querySelector('#manga_inp_path') &&
        document.querySelector('#mt_source_mount')) {
      const info = await send('read')
      if (!info) return
      let { fields, rev, data } = info
      // Only restore once during boot. A reload is required for Gradio's in-memory controls.
      const marker = 'mtLibraryRestoring'
      const reloading = sessionStorage.getItem(marker) === String(rev)
      sessionStorage.removeItem(marker)
      let changed = false
      if (!reloading) for (const k of fields) {
        if (typeof data[k] === 'string' && data[k] !== localStorage.getItem(k)) {
          localStorage.setItem(k, data[k])
          changed = true
        }
      }
      if (changed) {
        sessionStorage.setItem(marker, String(rev))
        location.reload()
        return
      }
      const read = () => Object.fromEntries(fields.map(k => [k, localStorage.getItem(k)]))
      let last = read(), pending = false, stopped = false
      async function flush() {
        if (stopped || pending) return
        const current = read()
        const delta = Object.fromEntries(fields.filter(k => current[k] !== null && current[k] !== last[k])
          .map(k => [k, current[k]]))
        if (!Object.keys(delta).length) return
        pending = true
        try {
          const result = await send('update', { rev, data: delta })
          if (!result?.rev) {
            // Another tab has a newer snapshot. Never overwrite it from stale state.
            stopped = true
            clearInterval(timer)
            return
          }
          rev = result.rev
          last = current
        } catch { clearInterval(timer) } finally { pending = false }
      }
      timer = setInterval(flush, 2400)
      addEventListener('pagehide', flush)
      document.addEventListener('visibilitychange', flush)
    } else if (++attempts < 60) setTimeout(start, 500)
  }
  const start = () => connect().catch(() => {})
  start()
})()
