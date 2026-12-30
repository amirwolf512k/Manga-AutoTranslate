const {test} = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const vm = require('node:vm')
const zlib = require('node:zlib')
const {webcrypto} = require('node:crypto')
const file = name => fs.readFileSync(path.join(__dirname, '..', name))
const parser = file('cloud-apps/launcher/source-client.js').toString()
const sources = vm.runInNewContext('('+parser+')', {URL, TextEncoder, crypto:webcrypto})
const rows = JSON.parse(zlib.inflateSync(file('cloud-apps/launcher/catalog.zlib')))
const source = rows.find(r => r[0] === 'MangaDex' && r[2] === 'en')[3]
const manga_url = 'https://mangadex.org/title/00000000-0000-0000-0000-000000000001'
test('the embedded clients use the same parser and bookmarks gate', () => {
  const ui = file('manga_app.py').toString().match(/_MT_SOURCE_JS\s*=\s*r"""([\s\S]*?)"""/)[1]
  assert.ok(ui.includes(parser))
  assert.ok(file('android/app/src/main/assets/sources.html').toString().includes(ui))
  assert.equal(zlib.inflateSync(file('cloud-apps/launcher/compat-sources.zlib')).toString(),ui.replaceAll('__WEB_HOST__','true'))
  new vm.Script(ui)
  const html=file('cloud-apps/launcher/index.html').toString()
  const script=html.split('<script>')[1].split('</script>')[0]
  new vm.Script(script.replace('/*SOURCE_PARSER*/',()=>parser).replace('/*DIRECTORY*/[]',()=>JSON.stringify(rows)))
})
test('local catalog filters adult sources and makes no network requests', async () => {
  const read = () => assert.fail('network')
  const res = await sources({op:'catalog'},rows,read)
  assert.ok(res.sources.length > 1000 && res.sources.length < rows.length)
  assert.ok(res.sources.every(r=>r[4]!=='NSFW'))
  for (const query of [{op:'batch'},{op:'chapters',manga_url:'https://example.org/'},{op:'pages'}]) {
    await assert.rejects(sources({source,...query},rows,read))
  }
})
test('MangaDex reads all feed pages without requesting images or downloads',async () => {
  const offsets=[]
  const read=async url=>{
    const u=new URL(url)
    assert.equal(u.hostname,'api.mangadex.org')
    assert.ok(u.pathname.endsWith('/feed'))
    assert.equal(u.searchParams.get('translatedLanguage[]'),'en')
    const offset=Number(u.searchParams.get('offset'))
    offsets.push(offset)
    const data=Array.from({length:offset?1:500},(_,i)=>({id:String(offset+i),attributes:{chapter:String(offset+i+1),pages:12}}))
    return JSON.stringify({total:501,data})
  }
  const res=await sources({op:'chapters',manga_url,source},rows,read)
  assert.deepEqual(offsets,[0,500])
  assert.equal(res.chapters.length,501)
  assert.equal(res.latest.number,501)
  assert.equal(res.latest.url,'https://mangadex.org/chapter/500')
  assert.ok(Number.isSafeInteger(res.latest.id))
})
