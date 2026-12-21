import test from 'node:test'
import assert from 'node:assert/strict'
import {crc32,deflateRawSync} from 'node:zlib'
import {openZips} from './public/archive.js'

function zip(entries,name='test.zip',compressed=false){
  const local=[],central=[]
  let offset=0
  for(const [path,text] of Object.entries(entries)){
    const filename=Buffer.from(path),data=Buffer.from(text)
    const body=compressed?deflateRawSync(data):data
    const h=Buffer.alloc(30),c=Buffer.alloc(46)
    h.writeUInt32LE(0x04034b50)
    h.writeUInt16LE(20,4)
    h.writeUInt16LE(0x800,6)
    h.writeUInt16LE(compressed?8:0,8)
    h.writeUInt32LE(crc32(data),14)
    h.writeUInt32LE(body.length,18)
    h.writeUInt32LE(data.length,22)
    h.writeUInt16LE(filename.length,26)
    c.writeUInt32LE(0x02014b50)
    h.copy(c,6,4,30)
    c.writeUInt32LE(offset,42)
    local.push(h,filename,body)
    central.push(c,filename)
    offset+=h.length+filename.length+body.length
  }
  const end=Buffer.alloc(22)
  end.writeUInt32LE(0x06054b50)
  end.writeUInt16LE(central.length/2,8)
  end.writeUInt16LE(central.length/2,10)
  end.writeUInt32LE(Buffer.concat(central).length,12)
  end.writeUInt32LE(offset,16)
  return new File([...local,...central,end],name)
}
test('ten mixed ZIPs preserve metadata, thumbnails and numeric order',async()=>{
  const files=[10,9,8,7,6,5,4,3,2].map(n=>zip({[n+'화 10 제목.mp4']:String(n),[n+'화 10 제목.jpg']:'jpg'+n}))
  files.push(zip({'root/video.mp4':'two','root/t.jpeg':'photo','root/metadata.json':JSON.stringify({videos:[
    {episode:2,part:2,title:'정말?!',file:'video.mp4',thumbnail:'t.jpeg'}
  ]})},'meta.zip',true))
  const {items,legacy}=await openZips(files)
  assert(legacy)
  assert.deepEqual(items.map(i=>i.episode),[2,2,3,4,5,6,7,8,9,10])
  assert.equal(items[0].title,'정말?!')
  assert.equal(await (await items[0].video.read()).text(),'two')
  assert.equal(await (await items[0].image.read()).text(),'photo')
  assert.equal(await (await items.at(-1).image.read()).text(),'jpg10')
  assert.equal((await openZips([files[0]])).items.length,1)
  await assert.rejects(openZips([...files,files[0]]),/10개/)
})
test('duplicates within one ZIP, across ZIPs and already registered',async()=>{
  const x={'01화 02 제목.mp4':'x'},y={'1화 2 제목2.mp4':'y'}
  await assert.rejects(openZips([zip({...x,...y})]),/중복/)
  await assert.rejects(openZips([zip(x),zip(y)]),/중복/)
  await assert.rejects(openZips([zip(x)],[{episode:1,part:2}]),/이미 등록/)
})
