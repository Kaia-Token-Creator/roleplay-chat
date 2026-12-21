import {test} from 'node:test'
import assert from 'node:assert/strict'
import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import {admin,tick,enqueue} from './queue.js'
import {describe,tags,check} from './public/shorts.js'
import {validChannel} from './youtube.js'
import worker from './worker.js'

function setup(){
  const db=new DatabaseSync(':memory:')
  db.exec(readFileSync(new URL('schema.sql',import.meta.url),'utf8'))
  db.exec("INSERT INTO dramas (id,title,link,synopsis,poster) VALUES('a','나의 드라마','https://example.com/','소개','img')")
  const env={ADMIN_PASSWORD:'test-only',YOUTUBE_CLIENT_ID:'test',YOUTUBE_CLIENT_SECRET:'test',YOUTUBE_REFRESH_TOKEN:'test',
    DB:{prepare(q){
      const stmt=db.prepare(q)
      let args=[]
      return {bind(...a){args=a;return this},first:()=>stmt.get(...args),all:()=>({results:stmt.all(...args)}),run:()=>({meta:stmt.run(...args)})}
    },batch:statements=>statements.map(s=>s.run())},
    SHORTS:{delete:async()=>{},put:async()=>{}}}
  return {db,env}
}
const call=(e,action,body)=>admin(new Request('https://test/',body?{method:'POST',body:JSON.stringify(body)}:{}),e,action).then(r=>r.json())
async function seed(){
  const {db,env}=setup()
  await call(env,'status')
  const items=[10,2,1].map(episode=>{
    for(const kind of ['video','image'])db.prepare('INSERT INTO yt_files VALUES(?,?,0,?)').run(kind+'/'+episode,15,Date.now())
    return {episode,part:1,title:'이게 말이 돼?!',video:'video/'+episode,image:'image/'+episode}
  })
  const payload={id:'a',tags:'#테스트',items}
  await enqueue(env,payload)
  const status=async()=>(await call(env,'status')).jobs[0]
  const calls=[]
  const yt={playlist:async()=>'list',start:async(d,i)=>'session'+i.episode,send:async i=>{calls.push(i.episode);return 'v'+i.episode},verify:async()=>true,add:async()=>{},thumbnail:async()=>{}}
  return {env,db,payload,status,calls,yt,run:()=>tick(env,()=>yt)}
}
test('한국어 양식 / 채널 검증',()=>{
  assert(validChannel({snippet:{customUrl:'@ShortDramaWatchMore'}}))
  assert(!validChannel({snippet:{customUrl:'@other'}}))
  assert.equal(tags(' #가 #가 #나'),'#가 #나')
  const d={title:'나의 드라마',link:'https://example.com',synopsis:'줄거리',tags:'#예시'}
  assert.match(describe(d,{title:'진짜?!',episode:12}),/^진짜\?!\n\(재생목록에서 순서대로보세요\)\n\n나의드라마 12화\n/)
  assert.throws(()=>check({...d,synopsis:'한'.repeat(2000)}))
})
test('숫자 순서, 중복과 동시 실행 차단, 썸네일만 재시도',async()=>{
  const {run,status,calls,yt,env,payload,db}=await seed()
  assert.equal(db.prepare('SELECT sum(claimed) n FROM yt_files').get().n,6)
  await assert.rejects(enqueue(env,payload))
  yt.thumbnail=async()=>{throw Error('thumbnail')}
  await Promise.all([run(),run()])
  assert.equal((await status()).items[0].state,'retrying')
  yt.thumbnail=async()=>{}
  db.exec("UPDATE yt_queue SET data=json_set(data,'$.until',0)")
  await run();await run();await run()
  assert.deepEqual(calls,[1,2,10])
  assert((await status()).items.every(i=>i.state==='done'))
  assert.equal(db.prepare('SELECT count(*) n FROM yt_files').get().n,0)
})
test('한도 대기, 일시정지, 취소, 공개 확인',async()=>{
  const {run,status,calls,yt,env}=await seed()
  const start=yt.start
  yt.start=async()=>{throw Object.assign(Error('quota'),{quota:true})}
  await run()
  assert((await status()).until>Date.now())
  yt.start=start
  await run()
  await call(env,'control',{id:'a',action:'pause'})
  await call(env,'control',{id:'a',action:'cancel',slot:'1-1'})
  await run();assert.equal(calls.length,0)
  await call(env,'control',{id:'a',action:'resume'})
  yt.verify=async()=>false;await run()
  assert.equal((await status()).items[0].state,'processing')
  yt.verify=async()=>true;await run()
  assert.deepEqual(calls,[2])
})
test('응답 유실 시 원래 세션 재사용',async()=>{
  const {run,status,yt,env,db}=await seed()
  yt.send=async()=>{throw Error('network')}
  await run()
  assert(!JSON.stringify(await status()).includes('session1'))
  db.exec("UPDATE yt_queue SET data=json_set(data,'$.until',0)")
  yt.start=async()=>{throw Error('duplicate')}
  yt.send=async(i,fresh)=>{assert.equal(fresh,false);return 'v1'}
  await run()
  assert.equal((await status()).items[0].state,'done')
})
test('관리자 인증 및 출처 확인',async()=>{
  const {env}=setup()
  const path='https://test/api/admin/yt/status'
  assert.equal((await worker.fetch(new Request(path),env)).status,401)
  const headers={Authorization:'Bearer test-only'}
  assert.equal((await worker.fetch(new Request(path,{method:'POST',headers}),env)).status,403)
  assert.equal((await worker.fetch(new Request(path,{headers}),env)).status,200)
})
test('YouTube HTTP 요청 • 공개 한국어, 기호, 아동용 아님, 위치, 썸네일',async t=>{
  const {env,status}=await seed()
  env.SHORTS.get=async()=>({size:15,body:new Uint8Array(15)})
  const seen=[]
  const mock=async (url,options)=>{
    const u=new URL(url)
    seen.push(u.pathname)
    const result=o=>Response.json(o)
    if(u.pathname==='/token')return result({access_token:'token'})
    if(u.pathname.endsWith('/channels'))return result({items:[{id:'channel',snippet:{customUrl:'@ShortDramaWatchMore'}}]})
    if(u.pathname.endsWith('/playlists')){
      const p=JSON.parse(options.body)
      assert.equal(p.snippet.title,'나의 드라마')
      assert.equal(p.snippet.defaultLanguage,'ko')
      assert.equal(p.status.privacyStatus,'public')
      return result({id:'playlist'})
    }
    if(u.pathname.startsWith('/upload/')&&u.pathname.endsWith('/videos')){
      const p=JSON.parse(options.body)
      assert.equal(p.snippet.title,'이게 말이 돼?! #드라마추천 #숏드라마')
      assert.equal(p.status.selfDeclaredMadeForKids,false)
      assert.equal(p.status.privacyStatus,'public')
      return new Response(null,{headers:{location:'https://www.googleapis.com/transfer'}})
    }
    if(u.pathname==='/transfer'){
      assert.equal(options.headers['Content-Range'],'bytes 0-14/15')
      return result({id:'vid'})
    }
    if(u.pathname.endsWith('/videos'))return result({items:[{status:{privacyStatus:'public',uploadStatus:'processed'}}]})
    if(u.pathname.endsWith('/playlistItems')){
      if(!options.body)return result({items:[]})
      assert.equal(JSON.parse(options.body).snippet.position,0)
      return result({id:'item'})
    }
    if(u.pathname.endsWith('/thumbnails/set'))return result({})
    throw Error('알 수 없는 엔드포인트')
  }
  t.mock.method(globalThis,'fetch',mock)
  await tick(env)
  const job=await status()
  assert.equal(job.items[0].state,'done',job.items[0].error)
  assert.equal(seen.at(-1),'/upload/youtube/v3/thumbnails/set')
})
test('전송 중 일시정지 요청 보존',async()=>{
  const {env,yt,run,status,calls}=await seed()
  yt.thumbnail=async()=>{await call(env,'control',{id:'a',action:'pause'})}
  await run()
  assert((await status()).paused)
  await run()
  assert.deepEqual(calls,[1])
})
test('연결 요청은 한 번만 사용하고 상태 응답에서 토큰 제외',async t=>{
  const {env,db}=setup()
  const {url}=await call(env,'connect',{})
  const params=new URL(url).searchParams
  const redirect=params.get('redirect_uri')+'?code=test&state='+params.get('state')
  t.mock.method(globalThis,'fetch',async url=>Response.json(url.includes('oauth2')?{access_token:'test',refresh_token:'secret-text'}:{items:[{snippet:{customUrl:'@shortdramawatchmore'}}]}))
  assert.equal((await worker.fetch(new Request(redirect),env)).status,200)
  assert.equal((await worker.fetch(new Request(redirect),env)).status,400)
  assert(!db.prepare("SELECT v FROM yt_config WHERE k='token'").get().v.includes('secret-text'))
  assert(!JSON.stringify(await call(env,'status')).includes('secret-text'))
})
test('404 blocks later episodes through three retries and manual recovery',async t=>{
  const {env,run,status,calls,yt}=await seed()
  let now=Date.now(),adds=0
  t.mock.method(Date,'now',()=>now)
  yt.add=async(list,id)=>{assert.equal(id,'v1');adds++;throw Error('404 videoNotFound')}
  for(let n=1;n<=3;n++){
    await run()
    const j=await status()
    assert.equal(j.items[0].retries,n)
    assert.equal(j.until,now+60000)
    now+=59999;await run();assert.equal(adds,n);now++
  }
  await run()
  assert.equal(adds,4)
  assert.equal((await status()).paused,true)
  assert.equal((await status()).items[0].state,'failed')
  assert((await call(env,'control',{action:'resume',id:'a'})).error)
  now+=3600000;await run()
  assert.deepEqual(calls,[1])
  yt.add=async()=>{}
  await call(env,'control',{action:'retry',id:'a',slot:'1-1'})
  await run();assert.equal((await status()).items[0].state,'done')
  await run();assert.deepEqual(calls,[1,2])
})
test('ambiguous playlist creation never creates a second playlist',async()=>{
  const {yt,run,status}=await seed()
  yt.playlist=async()=>{throw Error('lost response')}
  await run()
  assert((await status()).uncertain)
  assert((await status()).paused)
})

import {registerBatch} from './public/upload.js'
function extra(db,episode,part=1){
  const video='video/new'+episode+'-'+part
  db.prepare('INSERT INTO yt_files VALUES(?,?,0,?)').run(video,15,Date.now())
  return {id:'a',replay:true,tags:'#추가',items:[{episode,part,video,title:'추가'}]}
}
test('preflight and enqueue reject duplicate slots before claiming media',async()=>{
  const {env,db}=await seed()
  const b=extra(db,3)
  for(const items of [[...b.items,...b.items],[{...b.items[0],episode:2}]]){
    for(const action of ['preflight','enqueue'])assert.match((await call(env,action,{...b,items})).error,/중복/)
  }
  assert.equal(db.prepare('SELECT count(*) n FROM yt_files WHERE claimed=0').get().n,1)
})
test('live transfer, CAS loss and lost response retry only registration',async()=>{
  const {db,env,run,yt,status,calls}=await seed()
  const b=extra(db,3)
  const entered=Promise.withResolvers(),release=Promise.withResolvers()
  yt.thumbnail=async()=>{entered.resolve();await release.promise}
  const running=run()
  await entered.promise
  assert((await call(env,'preflight',b)).ok)
  const original=env.DB.batch
  let conflict=true,attempts=0
  env.DB.batch=stmts=>{
    if(stmts.length===2&&conflict){
      conflict=false
      db.exec("UPDATE yt_queue SET version=version+1,data=json_set(data,'$.marker',42)")
    }
    return original(stmts)
  }
  const stage={},messages=[]
  await registerBatch(async(action,payload)=>{
    assert.equal(action,'enqueue')
    assert.equal(payload,b)
    const r=await call(env,action,payload)
    if(++attempts===3){assert(r.ok);throw new TypeError('response lost')}
    return r
  },b,stage,async()=>{
    messages.push(stage.textContent)
    if(attempts===1){release.resolve();await running}
    if(attempts<=2)assert.equal(db.prepare('SELECT claimed FROM yt_files WHERE k=?').get(b.items[0].video).claimed,0)
    assert(attempts<=3)
  })
  assert.match(messages[0],/전송 중/)
  assert.match(messages[1],/갱신 중/)
  assert.equal(attempts,4)
  const j=await status()
  assert.equal(j.list,'list')
  assert.equal(j.items[0].state,'done')
  assert.deepEqual(j.items.map(i=>i.episode),[1,2,3,10])
  assert.equal(JSON.parse(db.prepare('SELECT data FROM yt_queue').get().data).marker,42)
  assert.deepEqual(calls,[1])
  assert.equal(db.prepare('SELECT claimed FROM yt_files WHERE k=?').get(b.items[0].video).claimed,1)
})
test('simultaneous first inserts merge on retry and reject competing slots',async()=>{
  const {env,db}=setup()
  await call(env,'status')
  const a=extra(db,7),b=extra(db,9),c=extra(db,8)
  c.items[0].episode=7
  const results=await Promise.all([enqueue(env,a),enqueue(env,b)])
  for(const [n,r] of results.entries())if(r.wait)assert((await enqueue(env,[a,b][n])).ok)
  await assert.rejects(enqueue(env,c),/중복/)
  assert.equal(db.prepare('SELECT sum(claimed) n FROM yt_files').get().n,2)
})
test('earlier additions preserve failed item, manual retry and playlist',async()=>{
  const {db,env,run,yt,status,calls}=await seed()
  await run();await run()
  yt.add=async()=>{throw Error('failed')}
  for(let i=0;i<4;i++){
    db.exec("UPDATE yt_queue SET data=json_set(data,'$.until',0)")
    await run()
  }
  await enqueue(env,extra(db,4))
  await run()
  assert((await status()).paused)
  assert((await call(env,'control',{id:'a',action:'resume'})).error)
  yt.add=async()=>{}
  await call(env,'control',{id:'a',action:'retry',slot:'10-1'})
  await run()
  assert.equal((await status()).items.at(-1).state,'done')
  await run()
  assert.deepEqual(calls,[1,2,10,4])
})
