import {order,validateSlots} from './shorts.js'
const table=Uint32Array.from({length:256},(_,i)=>{
  for(let j=0;j<8;j++)i=(i>>>1)^((i&1)?0xedb88320:0)
  return i
})
const invalid=()=>{throw Error('손상되었거나 지원하지 않는 ZIP입니다. UTF-8 일반 ZIP으로 저장하세요.')}
const view=async(blob,offset,len)=>new DataView(await blob.slice(offset,offset+len).arrayBuffer())
const dec=new TextDecoder('utf-8',{fatal:true})
function clean(s){
  if(typeof s!=='string'||s.startsWith('/')||s.includes('\\')||s.split('/').includes('..')||s.includes('\0'))invalid()
  return s.normalize('NFC')
}
// Read only the directory and one entry at a time, including for large archives.
async function directory(zip){
  const start=Math.max(0,zip.size-65557),tail=await view(zip,start,65557)
  let p=tail.byteLength-22
  while(p>=0&&(tail.getUint32(p,true)!==0x06054b50||p+22+tail.getUint16(p+20,true)!==tail.byteLength))p--
  if(p<0||tail.getUint32(p+4,true))invalid()
  const count=tail.getUint16(p+10,true),size=tail.getUint32(p+12,true),offset=tail.getUint32(p+16,true)
  if(count>1000||size>2000000||offset+size>start+p)invalid()
  const dir=await view(zip,offset,size),files=new Map()
  for(let n=0,j=0;n<count;n++){
    if(dir.getUint32(j,true)!==0x02014b50||dir.getUint16(j+8,true)&1)invalid()
    const u=k=>dir.getUint16(j+k,true),v=k=>dir.getUint32(j+k,true)
    const method=u(10),crc=v(16),pack=v(20),length=v(24),pos=v(42)
    const name=clean(dec.decode(new Uint8Array(dir.buffer,j+46,u(28))))
    j+=46+u(28)+u(30)+u(32)
    if(name.startsWith('__MACOSX/')||name.endsWith('/')||!/(\.mp4|\.jpe?g|metadata\.json)$/i.test(name))continue
    const limit=/\.mp4$/i.test(name)?50000000:2000000
    if(!length||length>limit)throw Error(name+' 용량을 확인하세요. MP4 최대 50MB, JPG 최대 2MB')
    if(files.has(name)||![0,8].includes(method)||pack>limit+65536)invalid()
    files.set(name,{name,length,crc,async read(){
      const h=await view(zip,pos,30)
      if(h.getUint32(0,true)!==0x04034b50)invalid()
      const from=pos+30+h.getUint16(26,true)+h.getUint16(28,true)
      if(from+pack>offset)invalid()
      let stream=zip.slice(from,from+pack).stream()
      if(method===8)stream=stream.pipeThrough(new DecompressionStream('deflate-raw'))
      const reader=stream.getReader(),parts=[]
      let bytes=0,c=-1
      while(true){
        const {value,done}=await reader.read()
        if(done)break
        bytes+=value.length
        if(bytes>length){await reader.cancel();invalid()}
        for(let b of value)c=table[(c^b)&255]^(c>>>8)
        parts.push(value)
      }
      if(bytes!==length||(~c>>>0)!==crc)invalid()
      return new Blob(parts)
    }})
  }
  return files
}
export async function openZip(zip){
  const files=await directory(zip)
  const videos=[...files.keys()].filter(s=>/\.mp4$/i.test(s))
  if(!videos.length||videos.length>100)throw Error('ZIP 하나당 MP4 1~100개를 선택하세요.')
  const metas=[...files.keys()].filter(s=>/(^|\/)metadata\.json$/i.test(s))
  if(metas.length>1)invalid()
  const meta=metas[0],prefix=meta?.slice(0,-13)||''
  const raw=meta?JSON.parse(await (await files.get(meta).read()).text()).videos:videos.map(file=>{
    const m=file.split('/').pop().match(/^(\d+)화\s+(\d+)\s+(.+)\.mp4$/i)
    if(!m)throw Error('파일명 예시 • 1화 1 제목.mp4')
    return {episode:+m[1],part:+m[2],title:m[3],file}
  })
  if(!Array.isArray(raw)||raw.length!==videos.length)invalid()
  validateSlots(raw)
  const seen=new Set()
  const items=raw.map(({episode,part,title,file,thumbnail})=>{
    const path=prefix+clean(file)
    if(typeof title!=='string'||!title.trim()||seen.has(path)||!videos.includes(path))invalid()
    seen.add(path)
    const jpg=thumbnail?prefix+clean(thumbnail):[...files.keys()].find(s=>/\.jpe?g$/i.test(s)&&s.replace(/\.jpe?g$/i,'')===path.slice(0,-4))
    if(jpg&&(!files.has(jpg)||!/\.jpe?g$/i.test(jpg)))invalid()
    return {episode,part,title:title.trim(),video:files.get(path),image:jpg?{...files.get(jpg)}:undefined}
  }).sort(order)
  return {items,legacy:!meta}
}

export async function openZips(files,existing=[]){
  if(!files.length||files.length>10)throw Error('같은 작품의 ZIP을 1~10개 선택하세요.')
  const items=[]
  let legacy=false
  for(const file of files){
    try{
      const zip=await openZip(file)
      items.push(...zip.items)
      legacy ||= zip.legacy
      validateSlots(items,existing)
    }catch(err){throw Error(file.name+' · '+err.message)}
  }
  return {items:items.sort(order),legacy}
}
