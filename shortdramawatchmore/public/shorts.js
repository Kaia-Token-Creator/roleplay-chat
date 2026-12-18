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
