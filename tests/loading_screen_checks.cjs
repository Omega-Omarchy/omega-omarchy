// Exercise real startup-script transitions with a minimal DOM, without a browser.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('assets/ui/loading.html', 'utf8');
const elements = new Map();
function element(id){
  if(!elements.has(id)) elements.set(id,{hidden:false,open:false,dataset:{},listeners:{},focus(){},addEventListener(k,f){this.listeners[k]=f;}});
  return elements.get(id);
}
const window = {listeners:{},addEventListener(k,f){this.listeners[k]=f;},location:{reload(){}}};
const document = {getElementById:element,documentElement:{classList:{add(){},remove(){}}}};
const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script\s*>/gi)];
assert.equal(scripts.length, 1, 'Expected one inline startup script');
vm.runInNewContext(scripts[0][1],{window,document});
const enter = (repeat=false) => ({key:'Enter',repeat,preventDefault(){this.prevented=true;},stopImmediatePropagation(){this.stopped=true;}});
window.listeners.keydown(enter());
assert.equal(window.omegaStartRequested,false);
window.omegaLoadingReady();
assert.equal(window.omegaStartRequested,false);
assert.equal(element('omega-start').hidden,false);
element('omega-feedback').open=true;
window.listeners.keydown(enter());
assert.equal(window.omegaStartRequested,false); // Enter in the report cannot start play.
element('omega-feedback').open=false;
window.listeners.keydown(enter(true));
assert.equal(window.omegaStartRequested,false);
window.listeners.keydown(enter());
assert.equal(window.omegaStartRequested,true);
window.omegaLoadingDismiss();
assert.equal(element('infobox').hidden,true);
const repeat=enter(true);window.listeners.keydown(repeat);assert.ok(repeat.stopped);
window.listeners.keyup(enter());
const next=enter();window.listeners.keydown(next);assert.ok(!next.stopped); // next press belongs to the installer
console.log('Startup readiness, confirmation, held-key suppression and feedback isolation passed');
