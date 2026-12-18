import {describe,suffix} from './public/shorts.js'
const api='https://www.googleapis.com/youtube/v3/'
const endpoint='https://www.googleapis.com/upload/youtube/v3/'
const oauth='https://oauth2.googleapis.com/token'
const scope='https://www.googleapis.com/auth/youtube'
const callback='https://shortdramawatchmore.roleplay-chat.com/api/youtube/callback'
const handle='@shortdramawatchmore'
export const validChannel=c=>c?.snippet?.customUrl?.toLowerCase()===handle
async function google(url,init){
  const r=await fetch(url,init)
  const x=await r.json().catch(()=>({}))
  if(!r.ok){
    const reason=x.error?.errors?.[0]?.reason||x.error?.status||(typeof x.error==='string'?x.error:'')
    const err=Error('YouTube '+r.status+' '+reason)
    err.code=r.status
    err.quota=/quotaExceeded|dailyLimitExceeded|uploadLimitExceeded/i.test(reason)
    throw err
  }
  return x
}
function exchange(e,params){
  return google(oauth,{method:'POST',body:new URLSearchParams({
    client_id:e.YOUTUBE_CLIENT_ID,client_secret:e.YOUTUBE_CLIENT_SECRET,...params
  })})
}
async function channel(token){
  const x=await google(api+'channels?part=snippet&mine=true',{headers:{Authorization:'Bearer '+token}})
  if(!validChannel(x.items?.[0]))throw Error('채널 불일치 • @ShortDramaWatchMore 계정을 선택하세요.')
  return x.items[0].id
}
async function key(e){
  const material=await crypto.subtle.digest('SHA-256',new TextEncoder().encode('youtube/v1/'+e.YOUTUBE_CLIENT_SECRET))
  return crypto.subtle.importKey('raw',material,'AES-GCM',false,['encrypt','decrypt'])
}
export async function connect(e){
  const state=crypto.randomUUID()
  await e.DB.prepare("INSERT OR REPLACE INTO yt_config VALUES('state',?,?)").bind(state,Date.now()).run()
  return {url:'https://accounts.google.com/o/oauth2/v2/auth?'+new URLSearchParams({client_id:e.YOUTUBE_CLIENT_ID,redirect_uri:callback,response_type:'code',access_type:'offline',prompt:'consent select_account',scope,state})}
}
export async function finish(e,url){
  const p=url.searchParams
  const used=await e.DB.prepare("DELETE FROM yt_config WHERE k='state' AND v=? AND ts>?").bind(p.get('state')||'',Date.now()-600000).run()
  if(!used.meta.changes||!p.get('code'))throw Error('연결을 취소했거나 만료됐어요. 다시 시도하세요.')
  const data=await exchange(e,{grant_type:'authorization_code',code:p.get('code'),redirect_uri:callback})
  await channel(data.access_token)
  if(!data.refresh_token)throw Error('장기 연결 권한이 없습니다. 다시 연결하세요.')
  const iv=crypto.getRandomValues(new Uint8Array(12))
  const encrypted=await crypto.subtle.encrypt({name:'AES-GCM',iv},await key(e),new TextEncoder().encode(data.refresh_token))
  const encoded=btoa(String.fromCharCode(...iv,...new Uint8Array(encrypted)))
  await e.DB.prepare("INSERT OR REPLACE INTO yt_config VALUES('token',?,?)").bind(encoded,Date.now()).run()
}
export async function youtube(e){
  const saved=await e.DB.prepare("SELECT v FROM yt_config WHERE k='token'").first()
  let refresh_token=e.YOUTUBE_REFRESH_TOKEN
  if(saved){
    const buf=Uint8Array.from(atob(saved.v),s=>s.charCodeAt(0))
    refresh_token=new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:buf.slice(0,12)},await key(e),buf.slice(12)))
  }
  if(!refresh_token)throw Error('유튜브 채널을 연결하세요.')
  const {access_token}=await exchange(e,{grant_type:'refresh_token',refresh_token})
  await channel(access_token)
  const headers={Authorization:'Bearer '+access_token}
  const call=(path,data)=>google(api+path,data?{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify(data)}:{headers})
  return {
    async playlist(d){
      return (await call('playlists?part=snippet,status',{snippet:{title:d.title,defaultLanguage:'ko',description:describe(d)},status:{privacyStatus:'public'}})).id
    },
    async start(d,i){
      const r=await fetch(endpoint+'videos?uploadType=resumable&part=snippet,status',{method:'POST',
        headers:{...headers,'Content-Type':'application/json','X-Upload-Content-Length':String(i.size),'X-Upload-Content-Type':'video/mp4'},
        body:JSON.stringify({snippet:{title:i.title+suffix,description:describe(d,i),categoryId:'24',defaultLanguage:'ko',defaultAudioLanguage:'ko'},status:{privacyStatus:'public',selfDeclaredMadeForKids:false}})})
      if(!r.ok){
        const reason=(await r.json().catch(()=>({}))).error?.errors?.[0]?.reason||''
        throw Object.assign(Error('업로드 시작 실패 '+r.status+' '+reason),{quota:/quotaExceeded|dailyLimitExceeded|uploadLimitExceeded/i.test(reason)})
      }
      const url=new URL(r.headers.get('location'))
      if(url.protocol!=='https:'||!/(^|\.)googleapis\.com$/.test(url.hostname))throw Error('세션 주소 오류')
      return url.href
    },
    async send(i,fresh){
      // Reconcile a lost response using the original resumable session, never a second insert.
      let offset=0
      const send=(range,body)=>fetch(i.session,{method:'PUT',headers:{...headers,'Content-Type':'video/mp4','Content-Range':range},body,redirect:'manual'})
      if(!fresh){
        const probe=await send('bytes */'+i.size,new Uint8Array())
        if(probe.ok)return (await probe.json()).id
        if(probe.status!==308)throw Error('세션 확인 실패 '+probe.status+' • Studio에서 중복 여부 확인 필요')
        const last=probe.headers.get('range')
        if(last)offset=Number(last.split('-')[1])+1
      }
      if(!Number.isSafeInteger(offset)||offset<0||offset>=i.size)throw Error('업로드 범위 확인 필요')
      const obj=await e.SHORTS.get(i.video,{range:{offset}})
      if(!obj||obj.size!==i.size)throw Error('원본 파일 확인 필요')
      const r=await send('bytes '+offset+'-'+(i.size-1)+'/'+i.size,obj.body)
      if(!r.ok)throw Error('영상 전송 오류 '+r.status)
      return (await r.json()).id
    },
    async verify(id){
      const {items}=await call('videos?part=status&id='+encodeURIComponent(id))
      const s=items?.[0]?.status
      if(!s||s.uploadStatus==='uploaded')return false
      if(s.uploadStatus!=='processed'||s.privacyStatus!=='public')throw Error('공개 확인 필요 • '+s.uploadStatus+' / '+s.privacyStatus+' '+(s.rejectionReason||s.failureReason||''))
      return true
    },
    async add(list,id,position){
      const found=await call('playlistItems?part=id&playlistId='+encodeURIComponent(list)+'&videoId='+encodeURIComponent(id))
      if(found.items?.length)return
      const snippet={playlistId:list,resourceId:{kind:'youtube#video',videoId:id},position}
      try{await call('playlistItems?part=snippet',{snippet})}
      catch(err){
        if(!/playlistOperationUnsupported|invalidPlaylistItemPosition|manualSortRequired/.test(err.message))throw err
        delete snippet.position
        await call('playlistItems?part=snippet',{snippet})
      }
    },
    async thumbnail(i){
      const obj=await e.SHORTS.get(i.image)
      if(!obj)throw Error('썸네일 파일 확인 필요')
      await google(endpoint+'thumbnails/set?uploadType=media&videoId='+encodeURIComponent(i.id),{method:'POST',headers:{...headers,'Content-Type':'image/jpeg'},body:obj.body})
    }
  }
}
