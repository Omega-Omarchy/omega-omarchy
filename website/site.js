'use strict';

// Measure the real navigation, including enlarged text and responsive changes.
const header = document.querySelector('.site-header');
new ResizeObserver(() => {
  document.documentElement.style.setProperty('--site-header-height', `${header.getBoundingClientRect().height}px`);
}).observe(header);

const scenes = {
  gameplay: {caption: 'Chapter 1 · The Corrupted Install', alt: 'David stands at the rim of a corruption pit below the Checksum Warden’s elevated vault.'},
  prologue: {caption: 'Prologue · Transfer in progress', alt: 'The Omarch King lies on a table between two articulated robots as blue consciousness-transfer waves surround him.'},
  battle: {caption: 'RPG encounter · The Package Bureaucrat', alt: 'David debates the Package Bureaucrat. Three meters show the targets for recruitment.'},
};
// Use the same local calendar as the game. The Hunt tab works year-round.
const calendar = [
  {start: 314, end: 314, image: 'pie', title: 'Pi Day · Irrational Desktop', object: 'a lattice pie'},
  {start: 1020, end: 1031, image: 'pumpkin', title: 'Halloween · Ghost in the Shell Script', object: 'a glowing jack-o’-lantern'},
  {start: 1220, end: 1231, image: 'present', title: 'Christmas · Super Key Sleigh', object: 'a wrapped present'},
];
const today = new Date();
const day = (today.getMonth() + 1) * 100 + today.getDate();
const featured = calendar.findIndex(route => route.start <= day && day <= route.end);
let hunt = featured === -1 ? calendar.length - 1 : featured;
const fidelities = {'sixteen-bit': '16-bit', high: 'High', ultra: 'Ultra'};
let scene = 'gameplay';
let fidelity = 'ultra';
const preview = document.querySelector('#game-preview');
function updatePreview() {
  document.querySelectorAll('[data-scene]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.scene === scene)));
  document.querySelectorAll('[data-fidelity]').forEach(button => button.setAttribute('aria-pressed', String(button.dataset.fidelity === fidelity)));
  document.querySelector('.game-window').dataset.detail = fidelity;
  document.documentElement.dataset.previewDetail = fidelity;
  document.dispatchEvent(new CustomEvent('omega-preview-detail', {detail: fidelity}));
  const route = calendar[hunt];
  const seasonal = scene === 'season';
  preview.alt = seasonal ? `David climbs toward ${route.object} in Chapter 1.` : scenes[scene].alt;
  preview.src = `assets/${seasonal ? route.image : scene}-${fidelity}.webp`;
  document.querySelector('#preview-caption').textContent = seasonal ? route.title : scenes[scene].caption;
  document.querySelector('[data-scene="season"]').textContent = seasonal ? 'Next hunt' : 'Hunt';
  document.querySelector('#preview-detail').textContent = fidelities[fidelity];
  document.querySelector('#preview-status').textContent = '';
}
preview.addEventListener('error', () => {
  document.querySelector('#preview-status').textContent = 'That screenshot could not load. Try another scene or reload the page.';
});
document.querySelectorAll('[data-scene]').forEach(button => button.addEventListener('click', () => {
  if (scene === 'season' && button.dataset.scene === scene) hunt = (hunt + 1) % calendar.length;
  scene = button.dataset.scene;
  updatePreview();
}));
document.querySelectorAll('[data-fidelity]').forEach(button => button.addEventListener('click', () => { fidelity = button.dataset.fidelity; updatePreview(); }));

if (featured !== -1) {
  scene = 'season';
  updatePreview();
}

const copyButton = document.querySelector('#copy-command');
copyButton.addEventListener('click', async () => {
  const code = document.querySelector('#install-command');
  const status = document.querySelector('#copy-status');
  try {
    await navigator.clipboard.writeText(code.textContent);
    copyButton.textContent = 'Copied';
    status.textContent = 'Commands copied. Paste them into your Linux terminal.';
  } catch {
    const selection = window.getSelection();
    const range = document.createRange();
    range.selectNodeContents(code);
    selection.removeAllRanges();
    selection.addRange(range);
    status.textContent = 'Commands selected. Copy them using your browser’s copy command.';
  }
});

// A touch-primary device with no attached mouse/trackpad reports a coarse
// pointer and no hover, regardless of what the user agent string claims
// (including an iPad in desktop-site mode). Redirected here from /play/
// too, via the ?nomobile flag, since that page can't rely on this script.
const params = new URLSearchParams(location.search);
const isMobile = matchMedia('(hover: none) and (pointer: coarse)').matches
  || /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);
if (isMobile || params.has('nomobile')) {
  const notice = document.querySelector('#mobile-notice');
  notice.hidden = false;
  document.querySelectorAll('.nav-play, #play-cta').forEach(link => { link.href = '#mobile-notice'; });
  if (params.has('nomobile')) {
    notice.scrollIntoView({block: 'center'});
    history.replaceState(null, '', location.pathname + location.hash);
  }
}
