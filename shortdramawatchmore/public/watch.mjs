import qrcode from './vendor/qrcode.mjs';

export function isMobileDevice(nav=navigator){
  return nav.userAgentData?.mobile===true || /Android|iPhone|iPad|iPod|Windows Phone|Mobile|IEMobile|Opera Mini/i.test(nav.userAgent||'') || (/Macintosh|MacIntel/i.test((nav.userAgent||'')+' '+(nav.platform||'')) && nav.maxTouchPoints>1);
}

export function qrTarget(drama,origin){
  // Keep the original affiliate URL verbatim for ordinary links. Very long
  // URLs use a first-party redirect to preserve QR readability.
  return new TextEncoder().encode(drama.link).length<=500 ? drama.link : origin+'/watch/'+encodeURIComponent(drama.id);
}

export function makeQR(value){
  qrcode.stringToBytes=s=>Array.from(new TextEncoder().encode(s));
  const qr=qrcode(0,'M');
  qr.addData(value,'Byte');
  qr.make();
  return qr;
}

const node=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;};
function qrImage(value){
  const qr=makeQR(value),n=qr.getModuleCount(),size=n+8,ns='http://www.w3.org/2000/svg';
  const svg=document.createElementNS(ns,'svg');
  svg.setAttribute('viewBox','0 0 '+size+' '+size);
  svg.setAttribute('role','img');
  svg.setAttribute('aria-label','모바일 시청 QR코드');
  svg.setAttribute('shape-rendering','crispEdges');
  const bg=document.createElementNS(ns,'rect');bg.setAttribute('width',size);bg.setAttribute('height',size);bg.setAttribute('fill','#fff');
  const path=document.createElementNS(ns,'path');let d='';
  for(let y=0;y<n;y++)for(let x=0;x<n;x++)if(qr.isDark(y,x))d+='M'+(x+4)+' '+(y+4)+'h1v1h-1z';
  path.setAttribute('d',d);path.setAttribute('fill','#111');svg.append(bg,path);return svg;
}

export function openWatchDialog(drama,trigger){
  document.querySelector('.watch-dialog')?.remove();
  const dialog=node('dialog','watch-dialog');
  dialog.setAttribute('aria-labelledby','watch-dialog-title');
  dialog.setAttribute('aria-describedby','watch-dialog-description');
  const panel=node('div','watch-panel');
  const badge=node('div','watch-phone');
  badge.setAttribute('aria-hidden','true');
  const phone=document.createElementNS('http://www.w3.org/2000/svg','svg');
  phone.setAttribute('viewBox','0 0 24 24');
  phone.innerHTML='<rect x="7" y="2" width="10" height="20" rx="2" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M10 5h4M11 19h2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>';
  badge.append(phone);
  const title=node('h2','','모바일 환경에서 접속 가능합니다');title.id='watch-dialog-title';
  const desc=node('p','watch-desc','휴대폰 카메라로 QR코드를 스캔하면 해당 드라마를 이어서 시청하실 수 있습니다.');desc.id='watch-dialog-description';
  const name=node('p','watch-drama',drama.title);
  const frame=node('div','watch-qr');
  try{frame.append(qrImage(qrTarget(drama,location.origin)));}catch{try{frame.append(qrImage(location.origin+'/watch/'+encodeURIComponent(drama.id)));}catch{frame.textContent='QR코드를 생성하지 못했습니다. 잠시 후 다시 시도해주세요.';}}
  const hint=node('p','watch-hint','스마트폰 기본 카메라로 스캔하세요.');
  const close=node('button','watch-close','닫기');close.type='button';close.onclick=()=>dialog.close();
  panel.append(badge,title,desc,name,frame,hint,close);dialog.append(panel);
  dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close();});
  dialog.addEventListener('close',()=>{dialog.remove();if(trigger?.isConnected)trigger.focus({preventScroll:true});},{once:true});
  document.body.append(dialog);dialog.showModal();close.focus();
}
