// Unit harness for report encoding/export. No browser or network is started.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('assets/ui/feedback.html', 'utf8');
const elements = new Map();
const downloads = [];
let blob;
let draft;
const payload = {context:{capturedUTC:'2026-10-09T12:00:00+00:00',scene:'edit',seed:'unicode/Ω?&',player:{tile:[14,77]}},screenshot:'data:image/png;base64,test'};
function element(id) {
  if (!elements.has(id)) elements.set(id, {value:'', textContent:'', open:false, listeners:{},
    addEventListener(name, fn){ this.listeners[name]=fn; },
    focus(){}, reset(){}, reportValidity(){ return true; },
    showModal(){this.open=true;}, close(){this.open=false;},
    click(){downloads.push({href:this.href,download:this.download});}, remove(){}});
  return elements.get(id);
}
const mockWindow = {addEventListener(){},open(url){draft=url;return {};}};
const mockURL = class extends URL {};
mockURL.createObjectURL = b => {blob=b;return 'blob:unit-report';};
mockURL.revokeObjectURL = () => {};
const context = {window:mockWindow, document:{getElementById:element,createElement:()=>element('download'),body:{appendChild(){}}},
  URL:mockURL,URLSearchParams,Blob,setTimeout(){},setInterval(){}};
const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script\s*>/gi)];
assert.equal(scripts.length, 1, 'Expected one inline feedback script');
const source = scripts[0][1].replace('/*OMEGA_INITIAL*/ null', JSON.stringify(payload));
vm.runInNewContext(source, context);
assert.equal(draft, undefined); // opening F cannot send a report
assert.deepEqual(JSON.parse(element('omega-feedback-context').textContent),payload.context);
element('omega-feedback-kind').value='Suggestion';
element('omega-feedback-summary').value='A & B / Ω';
element('omega-feedback-description').value='A reproducible detail\nSecond line.';
element('omega-feedback-form').listeners.submit({preventDefault(){}});
const link = new URL(draft);
assert.match(element('omega-feedback-status').textContent, /Save report/);
assert.equal(link.origin,'https://github.com');
assert.equal(link.pathname,'/Omega-Omarchy/omega-omarchy/issues/new');
assert.equal(link.searchParams.get('template'),'playtest.md');
assert.equal(link.searchParams.get('title'),'[Suggestion] A & B / Ω');
assert.ok(link.searchParams.get('body').includes('unicode/Ω?&'));
assert.ok(link.searchParams.get('body').includes('Second line.'));
element('omega-feedback-save').onclick();
(async()=>{
  assert.equal(await blob.text(),link.searchParams.get('body'));
  assert.equal(downloads[0].download,'omega-feedback-20261009120000.md');
  element('omega-feedback-image').onclick();
  assert.equal(downloads[1].href,payload.screenshot);
  draft=undefined;
  element('omega-feedback-description').value='語'.repeat(3000);
  element('omega-feedback-form').listeners.submit({preventDefault(){}});
  assert.equal(draft,undefined);
  assert.ok(element('omega-feedback-status').textContent.includes('too long'));
  const count=downloads.length;
  element('omega-feedback-description').value='   ';
  element('omega-feedback-save').onclick();
  assert.equal(downloads.length,count);
  console.log('Feedback draft URL, Markdown export, screenshot export and length guard passed');
})();
