export const suffix=' #드라마추천 #숏드라마'
export const order=(a,b)=>a.episode-b.episode||a.part-b.part
export function tags(s){
  const words=String(s||'').normalize('NFC').split(/[\s,#]+/).filter(w=>/^[\p{L}\p{N}_]{1,60}$/u.test(w))
  return [...new Set(words)].slice(0,59).map(w=>'#'+w).join(' ')
}
export function describe(d,item){
  const top=item?item.title:d.title
  const episode=item?d.title.replace(/\s/g,'')+' '+item.episode+'화\n':''
  return top+'\n(재생목록에서 순서대로보세요)\n\n'+episode+'드라마 전체 몰아보기는 프로필링크에서!\n'+d.link+'\n\n[드라마 정보]\n'+d.synopsis+'\n\n'+tags(d.tags)
}
export function check(d,i){
  const title=i?i.title+suffix:d.title
  if(!title.trim()||title.length>(i?100:150)||/[<>\r\n]/.test(title)||i&&!i.title.trim())throw Error('제목 길이와 금지 문자(< >)를 확인하세요. '+title)
  const desc=describe(d,i)
  if(/[<>]/.test(desc)||new TextEncoder().encode(desc).length>5000)throw Error('설명의 < > 문자를 제거하고 링크·줄거리·태그를 합쳐 5,000바이트 이내로 줄여주세요.')
}

// Keep an unfinished transfer or failure ahead of newly inserted earlier episodes.
export function currentItem(items){
  return items.find(i=>i.state==='failed')||
    items.find(i=>i.state!=='done'&&(i.state!=='queued'||i.session||i.id||i.step))||
    items.find(i=>i.state!=='done')
}
export const slot=i=>i.episode+'-'+i.part
export function validateSlots(items,existing=[]){
  if(!Array.isArray(items)||!items.length||items.length>1000)throw Error('영상은 총 1~1,000편까지 등록할 수 있습니다.')
  const old=new Set(existing.map(slot)),seen=new Set()
  for(const i of items){
    if(![i?.episode,i?.part].every(x=>Number.isInteger(x)&&x>0&&x<100000))throw Error('회차와 순번을 확인하세요.')
    const k=slot(i)
    if(old.has(k)||seen.has(k))throw Error(i.episode+'화 '+i.part+'번 중복 · '+(old.has(k)?'이미 등록된 영상입니다.':'ZIP에 같은 회차와 순번이 있습니다.'))
    seen.add(k)
  }
}
