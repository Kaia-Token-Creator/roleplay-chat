import test from 'node:test';
import assert from 'node:assert/strict';
import {isMobileDevice,qrTarget,makeQR} from './public/watch.mjs';
test('desktop and mobile devices',()=>{assert.equal(isMobileDevice({userAgent:'Mozilla Windows NT',maxTouchPoints:0}),false);assert.equal(isMobileDevice({userAgent:'Mozilla Android 15'}),true);assert.equal(isMobileDevice({userAgent:'Mozilla Macintosh',platform:'MacIntel',maxTouchPoints:5}),true);assert.equal(isMobileDevice({userAgent:'Mozilla Macintosh',platform:'MacIntel',maxTouchPoints:0}),false);});
test('QR preserves affiliate links; long links use watch redirect',()=>{const d={id:'sample',link:'https://example.com/play?ref=abc%2Fdef&episode=1'};assert.equal(qrTarget(d,'https://site.example'),d.link);const qr=makeQR(d.link);assert.ok(qr.getModuleCount()>=21);assert.equal(qr.isDark(0,0),true);assert.equal(qrTarget({...d,link:'https://example.com/?ref='+ 'x'.repeat(600)},'https://site.example'),'https://site.example/watch/sample');});
