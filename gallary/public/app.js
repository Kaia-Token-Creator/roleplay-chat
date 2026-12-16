'use strict';
const $=id=>document.getElementById(id), gallery=$('gallery'), dialog=$('viewer'), input=$('search');let next=null,token=0,current=null,loading=false;
function track(event,item){if(typeof window.gtag==='function')window.gtag('event',event,{item_id:item?.id||'',content_type:'ai_fan_art',item_name:item?.title||'',artist:item?.idol||'',group:item?.group_name||''})}
async function share(url,title){try{if(navigator.share)await navigator.share({title,url});else{await navigator.clipboard.writeText(url);alert('Link copied')}}catch(e){if(e.name!=='AbortError')alert('Could not share this link')}}
$('share').onclick=()=>share(location.origin,'K-POP WHAT IF');$('menu-button').onclick=()=>{const m=$('menu');m.hidden=!m.hidden;$('menu-button').setAttribute('aria-expanded',String(!m.hidden))};
const icons={download:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4"/></svg>',share:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 3.9m0-10.8-6.8 3.9"/></svg>'};
function photoControls(item){
 const fragment=document.createDocumentFragment(),chat=document.createElement('a'),actions=document.createElement('div'),download=document.createElement('a'),s=document.createElement('button');
 chat.className='chat-link';chat.href='https://roleplay-chat.com';chat.target='_blank';chat.rel='noopener noreferrer';chat.textContent='Start Roleplay Chat';chat.setAttribute('aria-label','Start Roleplay Chat');chat.addEventListener('click',()=>track('gallery_roleplay_click',item));
 actions.className='photo-actions';
 download.className='photo-icon';download.href=item.download;download.download='';download.title='Download photo';download.setAttribute('aria-label','Download photo');download.innerHTML=icons.download;download.addEventListener('click',()=>track('gallery_download',item));
 s.className='photo-icon';s.type='button';s.title='Share photo';s.setAttribute('aria-label','Share photo');s.innerHTML=icons.share;s.onclick=()=>{track('gallery_share',item);share(location.origin+'/image/'+item.id,item.title)};
 actions.append(download,s);fragment.append(chat,actions);return fragment;
}
function photoTile(item){
 const tile=document.createElement('article');tile.className='tile';
 const photo=document.createElement('div');photo.className='tile-photo';
 const b=document.createElement('a');b.className='open-photo';b.href='/image/'+item.id;b.setAttribute('aria-label','View '+item.title);
 const img=document.createElement('img');img.src=item.thumbnail;img.alt=item.title;img.loading='lazy';b.append(img);b.onclick=e=>{if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey||e.button!==0)return;e.preventDefault();openImage(item)};
 const overlay=document.createElement('div');overlay.className='photo-overlay';overlay.append(photoControls(item));
 const cap=document.createElement('span');cap.className='tile-caption';cap.textContent=item.idol+' · '+item.concept;
 photo.append(b,overlay);tile.append(photo,cap);return tile;
}
async function load(reset=true){if(!reset&&loading)return;const t=++token;if(reset){gallery.replaceChildren();next=null}loading=true;$('more').hidden=true;$('status').textContent='Loading images…';try{const r=await fetch('/api/images?'+new URLSearchParams({q:input.value,offset:reset?0:next}));if(!r.ok)throw Error();const data=await r.json();if(t!==token)return;next=data.next;for(const item of data.items)gallery.append(photoTile(item));$('status').textContent=gallery.children.length?'':'No images found. New fan art will appear here.';$('more').hidden=next===null}catch(e){if(t===token)$('status').textContent='Images could not load. Please try again.'}finally{if(t===token)loading=false}}
function openImage(item){current=item;track('gallery_image_view',item);$('image-title').textContent=item.title;$('large').src=item.image;$('large').alt=item.title;$('viewer-overlay').replaceChildren(photoControls(item));$('tags').replaceChildren();let credit=$('source-credit');if(!credit){credit=document.createElement('p');credit.id='source-credit';credit.className='disclaimer';$('tags').after(credit)}credit.textContent=item.rights_reference?'Reference credit and license: '+item.rights_reference+' · AI-transformed fan art':'';for(const tag of item.tags){const b=document.createElement('button');b.textContent=tag;b.onclick=()=>{dialog.close();input.value=tag;load()};$('tags').append(b)}if(!dialog.open)dialog.showModal()}
$('close').onclick=()=>dialog.close();dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close()});
$('search-form').onsubmit=e=>{e.preventDefault();load()};let debounce;input.addEventListener('input',()=>{clearTimeout(debounce);debounce=setTimeout(()=>load(),250)});$('filters').onclick=e=>{const b=e.target.closest('[data-query]');if(b){input.value=b.dataset.query;load()}};$('more').onclick=()=>{if(next!==null)load(false)};
load();if(location.pathname.startsWith('/image/'))fetch('/api/images?'+new URLSearchParams({id:location.pathname.slice(7)})).then(r=>r.ok?r.json():null).then(item=>{if(item)openImage(item)}).catch(()=>{});
