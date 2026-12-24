const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const manifest = JSON.parse(fs.readFileSync('assets/audio/audio-manifest.json'));
const cues = Object.fromEntries(Object.entries(manifest.cues).filter(([,c])=>c.kind==='sfx'));
const sources = [], listeners = {}, requests = [];
let context, finishManifest;
class AudioContext {
  constructor(options){assert.equal(options.latencyHint,'interactive');this.state='suspended';this.currentTime=0;this.destination={};context=this;}
  resume(){this.state='running';return Promise.resolve();}
  suspend(){this.state='suspended';return Promise.resolve();}
  decodeAudioData(){return Promise.resolve({duration:.2});}
  createGain(){return {gain:{value:0},connect(){},disconnect(){}};}
  createBufferSource(){const source={connect(node){this.gainNode=node;},disconnect(){},start(...args){this.startArgs=args;this.started=true;},stop(){this.stopped=true;}};sources.push(source);return source;}
}
const window={AudioContext,addEventListener(name,fn){listeners[name]=fn;}};
const document={currentScript:{src:'http://example.test/play/effects.js'}};
const fetch=async url=>{
  requests.push(String(url));
  if(String(url).endsWith('effects.json')) return new Promise(resolve=>{finishManifest=()=>resolve({ok:true,json:async()=>cues});});
  return {ok:true,arrayBuffer:async()=>new ArrayBuffer(2)};
};
const environment={window,document,location:{search:''},URL,URLSearchParams,fetch};
vm.runInNewContext(fs.readFileSync('assets/ui/effects.js','utf8'),environment);
const bridge=window.omegaEffects;
(async()=>{
  assert.equal(bridge.play('jump','ultra',.4),-1);
  bridge.configure('high',.5,.3); // Settings may arrive before the manifest.
  finishManifest();
  for(let i=0;i<50;i++) await Promise.resolve();
  assert.equal(sources.length,0); // Decode completion never replays the cold request.
  assert.equal(requests.filter(u=>u.endsWith('.ogg')).length,20);
  assert.ok(requests.some(u=>u.includes('/high/sfx/jump.ogg')));
  listeners.keydown();
  // SDL is initialized after this bridge. Effects may already be unlocked
  // while startup swallowed the SDK's first keyboard event for music.
  let musicResumes=0;
  const musicContext={state:'suspended',resume(){musicResumes++;this.state='running';return Promise.resolve();}};
  environment.Module={SDL2:{audioContext:musicContext}};
  const beforeUnlock=sources.length;
  bridge.unlock();
  assert.equal(musicContext.state,'running');
  assert.equal(musicResumes,1);
  bridge.unlock();
  assert.equal(musicResumes,1);
  assert.equal(sources.length,beforeUnlock); // Unlock never schedules playback.
  assert.equal(bridge.play('jump','high',.4),1);
  assert.equal(sources[0].startArgs.length,0); // No future scheduling.
  assert.equal(sources[0].gainNode.gain.value,.4);
  bridge.configure('high',0,0);
  assert.equal(sources[0].gainNode.gain.value,0);
  bridge.pause(true);
  musicContext.state='suspended';
  bridge.unlock();
  assert.equal(musicContext.state,'suspended');
  assert.equal(bridge.play('damage','high',.5),0);
  bridge.pause(false);bridge.configure('high',.5,.3);
  assert.equal(musicContext.state,'running');
  assert.equal(musicResumes,2);
  bridge.stop();assert.ok(sources[0].stopped);
  context.currentTime=1;
  assert.equal(bridge.play('block-break','high',.4),1);
  assert.equal(bridge.play('block-break','high',.4),0);
  context.currentTime=1.1;
  assert.equal(bridge.play('block-break','high',.4),1);
  context.currentTime=1.2;
  assert.equal(bridge.play('block-break','high',.4),0);
  bridge.stop();context.currentTime=2;
  for(const id of ['land','jump','double-jump','block-break','hit','collect','bomb','laser-charge']) assert.equal(bridge.play(id,'high',.4),1);
  const land=sources.find(s=>s.buffer&&!s.stopped);
  assert.equal(bridge.play('damage','high',.5),1);
  assert.ok(land.stopped);
  bridge.stop();assert.ok(sources.every(s=>s.stopped));
  bridge.configure('sixteen-bit',.5,.3);
  for(let i=0;i<50;i++) await Promise.resolve();
  context.currentTime=3;
  assert.equal(bridge.play('cow-reveal','sixteen-bit',.5),1);
  assert.equal(bridge.play('missing','sixteen-bit',.5),-1);
  console.log('Immediate scheduling, independent music unlock, late SDK initialization, feedback pause/resume, cold fallback, tiers, cooldowns and priority passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
