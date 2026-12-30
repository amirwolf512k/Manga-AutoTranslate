;(() => {
  if (self !== top || !isSecureContext) return
  const origin = location.origin
  const send = (op, args = {}) => chrome.runtime.sendMessage({ type: 'MT_LIBRARY', origin, op, ...args })
  let timer, observer
  const isTranslator = () => ['manga_api_keys', 'manga_inp_path', 'mt_source_mount']
    .every(id => document.getElementById(id))
  async function connect() {
    const offer = await send('offer')
    if (!offer?.exists || !isTranslator()) return
    const marker = 'mtLibraryRestoring'
    const reloading = sessionStorage.getItem(marker) === String(offer.rev)
    sessionStorage.removeItem(marker)
    // No page-controlled flag may authorize an import. A reload only
    // resumes synchronization for previously popup-linked origins.
    if (reloading && !offer.linked) return
    if (!reloading) {
      if (document.hidden) {
        await new Promise(resolve => document.addEventListener('visibilitychange', resolve, { once: true }))
      }
      const fa = (localStorage.getItem('mt.ui') || navigator.language || '').startsWith('fa')
      const question = fa
        ? 'نشانک‌ها، سابقهٔ خواندن و تنظیمات افزونه در این مترجم جایگزین شوند؟ کلیدها منتقل نمی‌شوند.'
        : 'Replace bookmarks, reading history and preferences on this translator with your extension data? API keys stay private.'
      if (!isTranslator() || document.hidden || !confirm('Manga AutoExtract\n' + origin + '\n\n' + question)) return
    }
    const info = await send(reloading ? 'read' : 'restoreOnce', { rev: offer.rev })
    if (!info || info.rev !== offer.rev || !isTranslator()) return
    let { fields, rev, data } = info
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
    if (!offer.linked) return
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
  }
  function attachSources(mount) {
    mount.setAttribute('data-mt-local-available', '1')
    mount.dispatchEvent(new Event('mtLocalChange'))
    // An isolated-world click plus a browser confirmation, scoped to this document.
    // No storage permission or profile import is involved in this connection.
    let connecting = false
    document.addEventListener('click', async e => {
      if (!e.isTrusted || connecting || globalThis.mtStopMetadata || !mount.isConnected) return
      const button = mount.shadowRoot?.getElementById('mtConnectDevice')
      if (!button || !e.composedPath().includes(button)) return
      const ask = document.documentElement.lang === 'fa'
        ? 'دریافت فهرست عمومی آثار و فصل‌ها با اینترنت این دستگاه برای این صفحه فعال شود؟'
        : 'Allow this page to load public title and chapter lists using your device?'
      if (!confirm(ask + '\n' + origin)) return
      connecting = true
      try {
        const ok = await chrome.runtime.sendMessage({type:'MT_CONNECT_DEVICE'})
        if (!ok) throw Error()
      } catch {
        button.textContent = document.documentElement.lang === 'fa' ? 'تلاش دوباره' : 'Retry'
      } finally { connecting = false }
    }, true)
  }
  let attached = false
  function detect() {
    // Gradio may not mount the API key field for free providers.
    const mount = document.getElementById('mt_source_mount')
    if (!attached && mount && document.getElementById('manga_inp_path')) {
      attached = true
      attachSources(mount)
    }
    if (!isTranslator()) return
    observer.disconnect()
    connect().catch(() => {})
  }
  // Recording and the popup may both be idle. Gradio may mount late.
  observer = new MutationObserver(detect)
  observer.observe(document.documentElement, { childList: true, subtree: true })
  detect()
})()
