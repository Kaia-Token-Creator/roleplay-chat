import test from 'node:test';
import assert from 'node:assert/strict';
import {readdirSync,readFileSync} from 'node:fs';
import {join} from 'node:path';
function scan(dir){
  for(const entry of readdirSync(dir,{withFileTypes:true})){
    if(entry.name.startsWith('.')||['gallary','node_modules'].includes(entry.name))continue;
    const p=join(dir,entry.name);
    if(entry.isDirectory())scan(p);
    else if(entry.name.toLowerCase().endsWith('.html')){
      const html=readFileSync(p,'utf8').toLowerCase();
      assert.ok(!html.includes('googlesyndication.com/pagead/js/adsbygoogle.js'),p);
      assert.ok(!html.includes('class="adsbygoogle"'),p);
    }
  }
}
test('AdSense loader is absent on non-gallery HTML pages',()=>scan('.'));
