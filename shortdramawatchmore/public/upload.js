import {openZips} from './archive.js'
import {tags,check,describe,suffix,currentItem} from './shorts.js'
const node=(tag,text,cls)=>{
  const n=document.createElement(tag)
  if(text!=null)n.textContent=text
  if(cls)n.className=cls
  return n
}
function button(label,fn,cls){
  const b=node('button',label,cls)
  b.type='button'
  b.onclick=async()=>{
    if(b.disabled)return
    b.disabled=true
    try{await fn()}catch(e){alert(e.message)}
    finally{b.disabled=false}
  }
  return b
}
function link(label,href){
  const a=node('a',label)
  a.href=href;a.target='_blank';a.rel='noopener noreferrer'
  return a
}
function field(label,n){
  const l=node('label',label)
  l.append(n)
  return l
}
const key=i=>i.episode+'-'+i.part
const labels={retrying:'자동 재시도 대기',queued:'대기',running:'진행 중',processing:'처리 중',failed:'실패',done:'성공'}
function renderJob(j,act){
  const box=node('section',null,'yt-job')
  const head=node('div',null,'top')
  head.append(node('h2',j.title))
  if(j.list)head.append(link('재생목록 ↗','https://www.youtube.com/playlist?list='+j.list))
  const n=j.items.length,count=s=>j.items.filter(i=>i.state===s).length
  const done=count('done'),failed=count('failed')
  const bar=node('progress')
  bar.max=n;bar.value=done
  const caption=node('strong','전체 '+n+'　성공 '+done+'　실패 '+failed+'　대기 '+ (count('queued')+count('retrying'))+'　진행 '+(count('running')+count('processing')))
  box.append(head,caption,bar)
  const current=currentItem(j.items)
  const stopped=current?.state==='failed'
  if(stopped)box.append(node('p','업로드 중지 · '+current.episode+'화 '+current.part+' 재시도 후 다음 편이 진행됩니다.','error'))
  else if(j.paused)box.append(node('p','일시정지됨','error'))
  else if(current?.state==='retrying')box.append(node('p','자동 재시도 '+current.retries+'/'+j.retryLimit+'회 · '+new Date(j.until).toLocaleTimeString('ko-KR')+' 이후 예정'))
  else if(j.until>Date.now())box.append(node('p','한도 대기 · '+new Date(j.until).toLocaleString('ko-KR')+' 재개 예정'))
  const tools=node('div',null,'tools')
  if(!stopped&&done+failed<n)tools.append(button(j.paused?'계속하기':'일시정지',()=>act(j,j.paused?'resume':'pause')))
  if(failed)tools.append(button('실패 건 재시도',()=>act(j,'retry')))
  box.append(tools)
  for(const i of j.items){
    const r=node('div',null,'yt-line '+i.state)
    const name=i.episode+'화 '+i.part+'　'+i.title
    r.append(i.id?link(name+' ↗','https://youtu.be/'+i.id):node('span',name),node('b',i.state==='running'?i.step:labels[i.state]))
    if(i.cancel&&!j.busy)r.append(button('취소',()=>confirm('이 영상을 대기열에서 제거할까요?')&&act(j,'cancel',key(i))))
    if(i.state==='failed'&&i===current)r.append(button('재시도',()=>act(j,'retry',key(i))))
    if(i.state==='failed'&&i.retries)r.append(node('small','자동 재시도 '+i.retries+'회 실패'))
    if(i.error)r.append(node('small',(i.state==='done'?'이전 오류 · ':'')+i.error+' · '+new Date(i.errorAt||i.at).toLocaleString('ko-KR')))
    box.append(r)
  }
  return box
}
export async function registerBatch(post,payload,stage,wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))){
  let failures=0
  for(;;){
    try{
      const result=await post('enqueue',payload)
      if(result.ok)return
      if(!result.wait)throw Error('대기열 등록 결과를 확인하세요.')
      failures=0
      stage.textContent=(result.wait==='lease'?'유튜브 전송 중':'대기열 갱신 중')+' · 등록 대기 중 · 임시 파일을 다시 올리지 않고 자동 재시도합니다. 창을 닫지 마세요.'
    }catch(err){
      if(!(err instanceof TypeError||err instanceof SyntaxError||err.status>=500)||++failures>5)throw err
      stage.textContent='등록 응답 확인 중 · 자동 재시도 '+failures+'/5 · 창을 닫지 마세요.'
    }
    await wait(3000+Math.random()*1500)
  }
}

export function uploads({app,f,top,save,msg,adminCall,auth,values,submit}){
  const base='/api/admin/yt/'
  const post=(a,b={})=>adminCall(base+a,'POST',b)
  const tabs=node('nav',null,'yt-tabs'),panel=node('section'),works=node('section')
  while(top.nextSibling)works.append(top.nextSibling)
  app.append(tabs,works,panel)
  let jobs=[],settings={},busy=false,selection=0,items=[],loaded=false,generation=0
  const box=node('section',null,'yt-box'),zip=node('input'),cast=node('input'),keywords=node('textarea'),hint=node('p','','muted'),rows=node('div'),stage=node('p',null,'yt-progress')
  zip.type='file';zip.multiple=true;stage.setAttribute('role','status');zip.accept='.zip,application/zip'
  cast.placeholder='선택 · 예) 유이안, 박지빈, 김시은'
  keywords.placeholder='#직접입력 또는 자동 생성'
  const detail=node('details'),preview=node('pre')
  detail.append(node('summary','설명 미리보기'),preview)
  const sample=()=>{
    const d={...values(),tags:keywords.value}
    preview.textContent='재생목록\n\n'+describe(d)+(items.length?'\n\n첫 영상 • '+items[0].title+suffix+'\n\n'+describe(d,items[0]):'')
  }
  detail.ontoggle=sample;f.addEventListener('input',()=>{if(detail.open)sample()})
  const auto=async()=>{
    const d=values()
    if(!d.title.trim()||!d.synopsis.trim())throw Error('제목과 줄거리를 입력하세요.')
    const token=selection
    const r=await post('tags',{title:d.title,synopsis:d.synopsis,cast:cast.value})
    if(token===selection){keywords.value=r.tags;sample()}
  }
  const run=button('작품 저장 및 유튜브 공개 업로드',async()=>{
    if(!f.reportValidity()||busy)return
    if(!values().title.trim()||!values().synopsis.trim()||!values().link.trim().startsWith('https://'))throw Error('제목, 줄거리, HTTPS 링크를 확인하세요.')
    if(!items.length)throw Error('업로드할 ZIP을 선택하세요.')
    if(!loaded||!settings.bucket||!settings.oauth||!settings.linked)throw Error('유튜브 업로드 탭에서 저장소와 채널 연결을 확인하세요.')
    if(save.disabled)throw Error('포스터 처리 중입니다.')
    const d=values()
    if(!d.id&&!d.poster)throw Error('포스터를 등록해주세요.')
    if(!d.id&&jobs.some(j=>j.title.trim()===d.title.trim()))throw Error('등록된 작품의 수정 버튼에서 ZIP을 추가하세요.')
    if(!confirm('@ShortDramaWatchMore에 '+items.length+'편을 순서대로 즉시 공개하고 작품을 사이트에 게시할까요?'))return
    const controls=[...app.querySelectorAll('button,input,textarea')].filter(x=>!x.disabled)
    controls.forEach(x=>x.disabled=true)
    busy=true
    const warn=e=>{e.preventDefault();e.returnValue=''}
    window.addEventListener('beforeunload',warn)
    try{
      msg.textContent=''
      stage.textContent='기존 대기열과 중복 확인 중…'
      await post('preflight',{id:d.id,title:d.title,items:items.map(({episode,part})=>({episode,part}))})
      if(!keywords.value.trim()){stage.textContent='작품 해시태그 생성 중…';await auto()}
      d.tags=tags(keywords.value)
      if(!d.tags)throw Error('해시태그를 확인하세요.')
      check(d)
      for(const i of items)check(d,i)
      const batch=[]
      for(const i of items){
        const stageFile=async(entry,kind)=>{
          if(entry.key)return entry.key
          stage.textContent='임시 저장 중 '+(batch.length+1)+' / '+items.length+' · '+i.episode+'화 '+i.part+' · 창을 닫지 마세요.'
          const body=await entry.read()
          const h=new Uint8Array(await body.slice(0,12).arrayBuffer())
          if(kind==='video'?String.fromCharCode(...h.slice(4,8))!=='ftyp':h[0]!==255||h[1]!==216)throw Error('파일 형식 오류 • '+entry.name)
          const r=await fetch(base+kind,{method:'PUT',headers:{Authorization:auth()},body})
          if(!r.ok)throw Error('파일 전송 실패 • '+entry.name+' • '+r.status)
          entry.key=(await r.json()).key
          return entry.key
        }
        batch.push({title:i.title,episode:i.episode,part:i.part,video:await stageFile(i.video,'video'),image:i.image?await stageFile(i.image,'image'):null})
      }
      stage.textContent='작품 게시 및 대기열 등록 중…'
      const id=await submit(d)
      await registerBatch(post,{id,items:batch,tags:d.tags,replay:true},stage)
      stage.textContent='전송 완료'
      await reload()
    }catch(e){stage.textContent='';msg.textContent=e.message;msg.className='error';throw e}
    finally{busy=false;controls.forEach(x=>x.disabled=false);window.removeEventListener('beforeunload',warn)}
  },'primary')
  run.hidden=true
  function showJobs(){
    works.hidden=true;panel.hidden=false;tab2.className='on';tab1.className=''
    refresh().catch(e=>panel.textContent=e.message)
  }
  async function reload(){
    sessionStorage.setItem('yt-tab','1')
    await submit()
  }
  const tab1=button('작품 관리',()=>{works.hidden=false;panel.hidden=true;tab1.className='on';tab2.className=''} ,'on')
  const tab2=button('유튜브 업로드',showJobs)
  tabs.append(tab1,tab2)
  panel.hidden=true
  async function act(j,action,slot){
    let playlist
    if(action==='retry'&&j.uncertain){
      playlist=prompt('생성 응답이 누락됐습니다. YouTube Studio에서 이 작품의 재생목록 ID를 확인해 입력하세요.')
      if(!playlist)return
    }
    await post('control',{id:j.drama,action,slot,playlist})
    await refresh()
  }
  async function refresh(){
    const seq=++generation
    const res=await adminCall(base+'status')
    if(seq!==generation||!app.contains(panel))return
    jobs=res.jobs;settings=res.settings;loaded=true
    const state=node('section',null,'yt-box')
    state.append(node('strong','@ShortDramaWatchMore'),node('p',[
      settings.bucket?'저장소 준비됨':'R2 연결 필요',
      settings.oauth?(settings.linked?'채널 등록됨':'채널 연결 필요'):'YouTube OAuth 설정 필요',
      settings.ai?'AI 키워드 사용 가능':'키워드 직접 입력'
    ].join(' · '),'muted'))
    if(!settings.oauth||!settings.bucket){
      const setup=node('details')
      setup.append(node('summary','최초 연결 설정 보기'),node('p','Cloudflare에서 R2를 활성화하고 shortdramawatchmore Worker의 SHORTS 바인딩을 확인하세요.'),node('p','Google Cloud에서 YouTube Data API v3를 사용 설정하고 웹 클라이언트의 승인된 리디렉션 URI에 아래 주소를 등록하세요.'),node('code','https://shortdramawatchmore.roleplay-chat.com/api/youtube/callback'),node('p','해시태그 자동 생성은 OPENAI_API_KEY를 설정하면 사용할 수 있어요.'))
      state.append(setup)
    }
    if(!settings.oauth)state.append(node('p','Worker 보안 변수에 YOUTUBE_CLIENT_ID와 YOUTUBE_CLIENT_SECRET을 등록하세요.','muted'))
    if(settings.oauth)state.append(button(settings.linked?'채널 다시 연결':'채널 연결',async()=>{
      const w=window.open('about:blank','_blank')
      if(!w)throw Error('팝업을 허용하세요.')
      try{w.opener=null;w.location.href=(await post('connect')).url}catch(e){w.close();throw e}
    }))
    state.append(button('새로고침',refresh))
    panel.replaceChildren(state,...jobs.map(j=>renderJob(j,act)))
    if(!jobs.length)panel.append(node('p','아직 전송한 작품이 없어요. 작품 관리에서 ZIP을 선택하세요.','muted'))
  }
  box.append(node('strong','유튜브 쇼츠'),field('같은 작품의 편집본 ZIP · 최대 10개 동시 선택',zip),hint)
  const more=node('section')
  more.append(field('출연 배우',cast),field('해시태그 · 비워두면 작품당 한 번 자동 생성',keywords),button('해시태그 생성',auto),rows,detail,stage,run)
  more.hidden=true;box.append(more)
  f.insertBefore(box,save)
  save.textContent='작품만 등록'
  function reset(){
    selection++;rows.replaceChildren();items=[];more.hidden=run.hidden=true;hint.textContent=stage.textContent='';zip.value=cast.value=keywords.value=''
  }
  f.addEventListener('reset',reset)
  zip.onchange=async()=>{
    const files=Array.from(zip.files)
    reset()
    if(!files.length)return
    const seq=selection
    try{
      if(files.length>10)throw Error('ZIP은 최대 10개까지 선택하세요.')
      hint.textContent=files.length+'개 ZIP 확인 중…'
      await refresh()
      if(seq!==selection)return
      const j=jobs.find(x=>x.drama===values().id)
      const a=await openZips(files,j?.items)
      if(seq!==selection)return
      items=a.items
      if(j?.tags)keywords.value=j.tags
      hint.textContent='ZIP '+files.length+'개 · '+items.length+'편 · JPG '+items.filter(i=>i.image).length+'장'+(a.legacy?' · 파일명에서 읽은 제목의 기호를 확인하세요.':' · 제목 기호 복원 완료')
      for(const i of items){
        const input=node('input')
        input.value=i.title;input.maxLength=100-suffix.length
        input.oninput=()=>i.title=input.value.trim()
        rows.append(field(i.episode+'화 '+i.part+(i.image?'':' · 썸네일 없음'),input))
      }
      more.hidden=run.hidden=!items.length;sample()
    }catch(e){if(seq===selection)hint.textContent=e.message}
  }
  const timer=setInterval(()=>{
    if(!app.contains(panel)){clearInterval(timer);return}
    if(!panel.hidden&&!document.hidden&&!busy)refresh().catch(()=>{})
  },10000)
  if(sessionStorage.getItem('yt-tab')){sessionStorage.removeItem('yt-tab');showJobs()}
}
