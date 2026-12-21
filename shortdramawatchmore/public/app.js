import {isMobileDevice,openWatchDialog} from './watch.mjs';
import {score,shuffled} from './search.js';
const app=document.querySelector('#app'),el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;};
const poster=(d)=>{const i=el('img','poster');i.src='/api/poster/'+encodeURIComponent(d.id);i.alt=d.title+' 포스터';i.loading='lazy';i.onerror=()=>{i.removeAttribute('src');};return i;};
const row=(d,admin=false)=>{const r=el(admin?'article':'a','item');if(!admin){if(isMobileDevice()){r.href=d.link;r.target='_blank';r.rel='noopener noreferrer sponsored';}else{r.href='#';r.setAttribute('aria-haspopup','dialog');r.addEventListener('click',e=>{e.preventDefault();openWatchDialog(d,r);});r.addEventListener('auxclick',e=>{if(e.button===1){e.preventDefault();openWatchDialog(d,r);}});}}const info=el('div','info');info.append(el('h2','',d.title),el('p','',d.synopsis));if(!admin)info.append(el('span','watch','이어서 시청하기 →'));r.append(poster(d),info);return {r,info};};
async function call(path,opts={}){const r=await fetch(path,opts);const d=await r.json();if(!r.ok)throw Object.assign(Error(d.error||'요청 실패'),{status:r.status});return d;}
async function publicPage(){app.replaceChildren();const search=el('div','search'),input=el('input');input.type='search';input.maxLength=200;input.placeholder='드라마 제목 검색';input.setAttribute('aria-label','드라마 제목 검색');search.append(input);const list=el('div');app.append(search,list);let data;try{data=shuffled(await call('/api/dramas'));}catch(e){list.append(el('p','error',e.message));return;}function render(){const q=input.value;const found=data.map(d=>({d,s:score(q,d.title,d.synopsis)})).filter(v=>v.s>0).sort((a,b)=>b.s-a.s);list.replaceChildren(...found.map(v=>row(v.d).r));if(!found.length)list.append(el('p','muted',q?'검색 결과가 없습니다.':'등록된 드라마가 없습니다.'));}input.addEventListener('input',render);render();}
let password='',editing=null;
const auth=()=>'Bearer b64.'+btoa(Array.from(new TextEncoder().encode(password),b=>String.fromCharCode(b)).join(''));
const adminCall=(path,method='GET',body)=>call(path,{method,headers:{Authorization:auth(),...(body?{'Content-Type':'application/json'}:{})},...(body?{body:JSON.stringify(body)}:{})});
function login(){app.replaceChildren();const f=el('form'),p=el('input'),msg=el('p','error');p.type='password';p.placeholder='관리자 비밀번호 (8자 이상)';p.autocomplete='current-password';p.required=true;const b=el('button','primary','로그인');f.append(el('h2','','관리자 로그인'),el('span','muted','작품 관리 · 유튜브 업로드'),p,b,msg);app.append(f);f.onsubmit=async e=>{e.preventDefault();password=p.value;b.disabled=true;try{await manage();}catch(e){password='';msg.textContent=e.message;b.disabled=false;}};}
async function compress(file){if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>20*1024*1024)throw Error('JPG, PNG, WEBP 20MB 이하만 가능합니다.');const im=await createImageBitmap(file);const c=document.createElement('canvas');const k=Math.min(1,750/Math.max(im.width,im.height));c.width=Math.max(1,Math.round(im.width*k));c.height=Math.max(1,Math.round(im.height*k));c.getContext('2d').drawImage(im,0,0,c.width,c.height);im.close();for(const q of [.85,.7,.5,.3]){const s=c.toDataURL('image/webp',q);if(s.length<=500000)return s;}throw Error('포스터 용량이 너무 큽니다.');}
async function manage(){const data=await adminCall('/api/admin/dramas');app.replaceChildren();const top=el('div','top'),logout=el('button','','로그아웃');logout.onclick=()=>{password='';editing=null;login();};top.append(el('h2','','작품 관리'),logout);const f=el('form'),title=el('input'),syn=el('textarea'),link=el('input'),file=el('input'),url=el('input'),preview=el('img','preview'),msg=el('div');msg.id='msg';msg.setAttribute('role','status');title.required=syn.required=link.required=true;title.maxLength=200;syn.maxLength=5000;link.type='url';url.type='url';file.type='file';file.accept='image/jpeg,image/png,image/webp';preview.hidden=true;let image='';let pending=false;const wrap=(label,input)=>{const x=el('label','',label);x.append(input);return x;};const save=el('button','primary','등록'),cancel=el('button','','취소');cancel.type='button';cancel.hidden=true;function reset(){editing=null;f.reset();image='';preview.hidden=true;preview.removeAttribute('src');save.textContent='작품만 등록';cancel.hidden=true;}cancel.onclick=reset;file.onchange=async()=>{if(!file.files[0])return;pending=true;save.disabled=true;try{image=await compress(file.files[0]);url.value='';preview.src=image;preview.hidden=false;msg.textContent='';}catch(e){msg.textContent=e.message;image='';}finally{pending=false;save.disabled=false;}};url.oninput=()=>{image='';file.value='';preview.hidden=true;};f.append(wrap('포스터 업로드',file),wrap('또는 포스터 HTTPS 주소',url),preview,wrap('제목',title),wrap('줄거리',syn),wrap('제휴 링크',link),save,cancel,msg);app.append(top,f,el('h2','','등록된 작품 ('+data.length+')'));for(const d of data){const {r,info}=row(d,true),tools=el('div','tools'),edit=el('button','','수정'),del=el('button','','삭제');edit.onclick=()=>{reset();editing=d.id;title.value=d.title;syn.value=d.synopsis;link.value=d.link;preview.src='/api/poster/'+d.id;preview.hidden=false;save.textContent='수정 저장';cancel.hidden=false;window.scrollTo({top:0,behavior:'smooth'});};del.onclick=async()=>{if(!confirm(d.title+' 작품을 삭제할까요?'))return;try{await adminCall('/api/admin/dramas/'+d.id,'DELETE');editing=null;await manage();}catch(e){alert(e.message);}};tools.append(edit,del);info.append(tools);app.append(r);}const values=()=>({id:editing,title:title.value.trim(),synopsis:syn.value.trim(),link:link.value.trim(),poster:image||url.value.trim()})
const submit=async d=>{
  if(!d){editing=null;return manage()}
  const result=await adminCall('/api/admin/dramas',d.id?'PUT':'POST',d)
  editing=result.id
  save.textContent='수정 저장'
  cancel.hidden=false
  return result.id
}
f.onsubmit=async e=>{
  e.preventDefault()
  if(pending)return
  save.disabled=true
  try{
    const d=values()
    if(!editing&&!d.poster)throw Error('포스터를 등록해주세요.')
    await submit(d)
    await submit()
    document.querySelector('#msg').textContent='저장되었습니다.'
  }catch(e){msg.textContent=e.message;msg.className='error';save.disabled=false}
}
try{
  const {uploads}=await import('./upload.js')
  if(app.contains(f))uploads({app,f,top,save,msg,adminCall,auth,values,submit})
}catch{
  msg.textContent='유튜브 업로드 화면을 불러올 수 없어요. 새로고침 후 다시 시도하세요.'
  msg.className='error'
}
}
if(/^\/manage\/?$/.test(location.pathname)){document.querySelector('.mobile-notice')?.remove();document.title='작품 관리 | 숏드라마 더보기';const header=document.querySelector('header'),boost=el('a','admin-boost-link','RS Boost ↗');boost.href='https://cps.reelshort.com/';boost.target='_blank';boost.rel='noopener noreferrer';boost.title='ReelShort 제휴 관리자 페이지 (새 창)';header.classList.add('admin-header');header.insertBefore(boost,header.querySelector('.header-youtube'));login();}else publicPage();
