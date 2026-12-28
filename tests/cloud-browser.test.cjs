const test = require('node:test')
const assert = require('node:assert/strict')
const vm = require('node:vm')
const fs = require('node:fs')
const path = require('node:path')
const html = fs.readFileSync(path.join(__dirname,'../cloud-apps/launcher/index.html'),'utf8')
const script = html.slice(html.indexOf('const winReader='),html.indexOf('async function poll()'))

test('Windows opens the original site, validates the frame and returns only approved links', async () => {
  let receive, fromReader
  const actions=[], sent=[]
  const frame={contentWindow:{postMessage:(data,origin)=>sent.push([data,origin])}}
  const dest={URL:'https://demo.gradio.live',Proof:'key'}
  const webview={postMessage:s=>actions.push(s),addEventListener:(_,fn)=>{fromReader=fn}}
  const ctx={window:{chrome:{webview}}, URL,frame, DIRECT:-2, active:0,statusData:{android:false},
    currentEndpoint:()=>dest, $:()=>({hidden:false}), t:s=>s, confirm:()=>true,
    addEventListener:(type,fn)=>{if(type==='message')receive=fn},
    warn:()=>assert.fail('unexpected bridge failure')}
  vm.runInNewContext(script,ctx)
  const send=(data,origin=dest.URL)=>receive({source:frame.contentWindow,origin,data})
  const request={type:'mtOpenSite',url:'https://asurascans-com.translate.goog/comics/overgeared-c987e2a8/chapter/353?lang=en&_x_tr_sl=auto'}
  await send(request,'https://other.example')
  assert.deepEqual(actions,[])
  await send({type:'mtShellPing'})
  assert.equal(sent[0][0].nativeBrowser,true)
  await send(request)
  assert.deepEqual(actions,['open https://asurascans.com/comics/overgeared-c987e2a8/chapter/353?lang=en'])
  assert.equal(ctx.originalSite('https://my--site-com.translate.goog/test'),'https://my-site.com/test')
  assert.throws(()=>ctx.originalSite('https://user@example.com/'))
  fromReader({data:'MTCHAPTER ["javascript:alert(1)"]'})
  assert.equal(sent.length,1)
  fromReader({data:'MTCHAPTER ["https://reader.example/1","https://reader.example/2"]'})
  assert.equal(sent[1][0].links,'https://reader.example/1\nhttps://reader.example/2')
  assert.equal(sent[1][1],dest.URL)
  assert.equal(actions[1],'close')
  ctx.frame={}
  fromReader({data:'MTCHAPTER ["https://reader.example/3"]'})
  assert.equal(sent.length,2)
})
