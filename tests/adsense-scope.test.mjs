import test from 'node:test';
import assert from 'node:assert/strict';
import {readdirSync,readFileSync} from 'node:fs';
import {join} from 'node:path';
function scan(dir){for(const entry of readdirSync(dir,{withFileTypes:true})){if(entry.name.startsWith('.')||['gallary','node_modules'].includes(entry.name))continue;const p=join(dir,entry.name);if(entry.isDirectory())scan(p);else if(/\\.html$/i.test(entry.name))assert.doesNotMatch(readFileSync(p,'utf8'),/googlesyndication\\.com\\/pagead\\/js\\/adsbygoogle\\.js|<ins[^>]*class=["'][^"']*adsbygoogle/i,p)}}
test('AdSense loader is absent on non-gallery HTML pages',()=>scan('.'));
