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

function routing(overrides={}) {
  const ui=file('manga_app.py').toString()
  const js=ui.slice(ui.indexOf('function usableMetadata('),ui.indexOf('function serverCall(payload)'))
  const calls=[]
  const state={
    native:false,window:{},localWeb:true,shellOrigin:'',shellDenied:false,
    webRows:async()=>rows,deviceRead:()=>{},localFailures:new Map(),dlg:{open:true},
    revision:1,browsing:true,browseMode:'auto',shellReady:Promise.resolve(),setTimeout,clearTimeout,
    sourceMetadata:async()=>{calls.push('device');throw Error('CORS')},
    serverCall:async()=>{calls.push('server');return {cards:[{}]}},
    ...overrides
  }
  vm.runInNewContext(js,state)
  return {state,calls}
}
test('automatic browsing recovers from CORS and remembers failures per source and operation',async()=>{
  const {state,calls}=routing()
  for(const name of [source,source,'other'])await state.apiOnce({op:'browse',source:name})
  await state.apiOnce({op:'chapters',source})
  assert.deepEqual(calls,['device','server','server','device','server','device','server'])
})
test('Cloud keeps local results and retries missing entries through the main engine',async()=>{
  const {state,calls}=routing({shellOrigin:'http://127.0.0.1:8080',cloudBrowse:async()=>({cards:[{}]})})
  await state.apiOnce({op:'browse',source})
  assert.deepEqual(calls,[])
  state.cloudBrowse=async()=>({cards:[]})
  await state.apiOnce({op:'browse',source})
  state.cloudBrowse=async()=>{throw Error('offline')}
  await state.apiOnce({op:'browse',source})
  assert.deepEqual(calls,['server','server'])
})
test('a failed local lookup cannot trigger unapproved, background or stale server reads',async()=>{
  for(const options of [{browseMode:'device'},{browsing:false},{op:'brief'},{cancel:true}]){
    const {state,calls}=routing(options)
    if(options.cancel)state.sourceMetadata=async()=>{calls.push('device');state.revision++;throw Error('offline')}
    await assert.rejects(state.apiOnce({op:options.op||'chapters',source}))
    assert.deepEqual(calls,['device'])
  }
})
test('incomplete local chapter lists survive an unavailable fallback',async()=>{
  const chapters=[{number:58},{number:1}]
  let tried=false
  const {state}=routing({sourceMetadata:async()=>({chapters}),serverCall:async()=>{tried=true;throw Error('offline')}})
  assert.equal((await state.apiOnce({op:'chapters',source})).chapters,chapters)
  assert.equal(tried,true)
})
test('Comix latest reads public page data when the API fails and excludes unrelated rows',async()=>{
  const query=order=>JSON.stringify(['manga','list',{order}])
  const textContent=JSON.stringify({queries:{
    [query({score:'desc'})]:{items:[{title:'Other',url:'/title/2-other'}]},
    [query({chapter_updated_at:'desc'})]:{items:[{title:'Demo',url:'/title/1-demo',latestChapter:4}]}
  }})
  const content={querySelector:()=>({textContent}),querySelectorAll:()=>[]}
  const document={createElement:()=>({content})}
  const read=vm.runInNewContext('('+parser+')',{document,URL,TextEncoder,crypto:webcrypto})
  const data=await read({op:'browse',latest:true,source:'1'},[['Comix','https://comix.li','en','1']],async()=>'<html/>')
  assert.equal(data.cards.length,1)
  assert.equal(data.cards[0].title,'Demo')
  assert.equal(data.cards[0].last.number,4)
})
