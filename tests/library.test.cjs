// Run with node --test tests/library.test.cjs
const { test } = require('node:test')
const assert = require('node:assert/strict')
const vm = require('node:vm')
const fs = require('node:fs')
const path = require('node:path')

test('library isolates origins, excludes credentials and rejects stale writes', async () => {
  const store = {}
  let listener
  const chrome = {
    runtime: {
      getURL: n => 'chrome-extension://example/' + n,
      onMessage: { addListener: fn => { listener = fn } }
    },
    storage: { local: {
      setAccessLevel: async level => assert.equal(level.accessLevel, 'TRUSTED_CONTEXTS'),
      get: async () => structuredClone(store),
      set: async value => Object.assign(store, structuredClone(value)),
      remove: async k => delete store[k]
    } }
  }
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../extract/library.js'), 'utf8'), { chrome, URL })
  const popup = { url:chrome.runtime.getURL('popup.html') }
  const origin = 'https://reader.example'
  const tab = { tab:{ id:1 }, frameId:0, origin }
  const send = (sender,op,args={}) => new Promise(resolve => {
    listener({ type:'MT_LIBRARY', origin, op, ...args }, sender, resolve)
  })
  const data = { mtV2Library:'[1]', manga_keys_v1:'private', manga_sid:'private', manga_autotranslate_form_v2:'private' }
  assert.equal(await send(tab,'read'), null)
  assert.equal(await send(tab,'save',{ data }), null)
  assert.equal((await send(popup,'save',{ data })).rev, 1)
  assert.equal((await send(tab,'read')).data.mtV2Library,'[1]')
  assert.equal(await send({ ...tab,origin:'https://other.example' },'read'),null)
  assert.equal(await send({ ...tab,frameId:2 },'read'),null)
  assert.equal(await send(tab,'forget'),null)
  assert.equal((await send(tab,'update',{ rev:1,data:{ mtV2Library:'[]' } })).rev,2)
  assert.equal((await send(tab,'update',{ rev:1,data })).stale,true)
  assert.equal((await send(tab,'read')).data.mtV2Library,'[]')
  assert.equal(JSON.stringify(store).includes('private'),false)
  await send(popup,'unlink')
  assert.equal(await send(tab,'read'),null)
  assert.equal((await send(popup,'load',{ origin:'https://new.example' })).data.mtV2Library,'[]')
  await send(popup,'forget')
  assert.equal(Object.keys(store).length,0)
})
