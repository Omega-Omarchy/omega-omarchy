// Short effects and gameplay music use Web Audio. Credits retain SDL seeking.
(() => {
  'use strict';
  const base = new URL('.', document.currentScript.src);
  const buffers = new Map(), loading = new Map(), voices = [];
  const lastPlayed = new Map(), buses = {sfx: .64, ui: .6};
  let context = null, cues = {}, tier = 'ultra', paused = false;
  let lastInput = 0, lastKey = '', lastPlay = null;
  const recent = [];
  const debug = new URLSearchParams(location.search).has('audio_debug');
  const AudioContext = window.AudioContext || window.webkitAudioContext;
  try { if (AudioContext) context = new AudioContext({latencyHint: 'interactive'}); } catch (_) {}

  // Decode off the simulation path. Keep the previous loop for short detours
  // (such as the Cow Level), never the entire campaign in uncompressed PCM.
  const tracks = new Map();
  let active = null, request = null, queued = null, level = 0, scoreError = '';

  function scoreVolume(value) {
    level = Math.max(0, Math.min(1, Number(value) || 0));
    if (level && queued) {
      score(...queued);
      return;
    }
    if (!active) return;
    const gain = active.gain.gain;
    gain.cancelScheduledValues(context.currentTime);
    if (level === 0) gain.value = 0;
    else gain.setTargetAtTime(level, context.currentTime, .035);
  }

  function stopScore() {
    request?.abort();
    request = null;
    queued = null;
    if (!active) return;
    const {source, gain} = active;
    active = null;
    const now = context.currentTime;
    gain.gain.cancelScheduledValues(now);
    gain.gain.setTargetAtTime(0, now, .025);
    source.stop(now + .14);
  }

  async function score(file, digest, loop) {
    stopScore();
    scoreError = '';
    if (!context) return;
    // Avoid a download for a muted scene. Never replay a missed victory.
    if (!level) {
      if (loop) queued = [file, digest, loop];
      return;
    }
    const controller = request = new AbortController();
    try {
      let buffer = tracks.get(file);
      if (!buffer) {
        const url = new URL('audio/' + file.replace(/\.ogg$/, '-' + digest + '.ogg'), base);
        const response = await fetch(url, {signal: controller.signal});
        if (!response.ok) throw new Error('score unavailable');
        buffer = await context.decodeAudioData(await response.arrayBuffer());
        // Decoding itself cannot be cancelled. Never start a skipped scene.
        if (controller.signal.aborted) return;
      }
      tracks.delete(file);
      tracks.set(file, buffer);
      if (tracks.size > 2) tracks.delete(tracks.keys().next().value);
      const source = context.createBufferSource(), gain = context.createGain();
      source.buffer = buffer;
      source.loop = !!loop;
      source.connect(gain);
      gain.connect(context.destination);
      gain.gain.value = 0;
      gain.gain.setTargetAtTime(level, context.currentTime, .015);
      source.onended = () => {
        if (active?.source === source) active = null;
        source.disconnect();
        gain.disconnect();
      };
      source.start();
      active = {source, gain, file};
    } catch (_) {
      if (!controller.signal.aborted) scoreError = file;
    }
  }

  function release(voice, stop = false) {
    const index = voices.indexOf(voice);
    if (index >= 0) voices.splice(index, 1);
    voice.source.onended = null;
    if (stop) { try { voice.source.stop(); } catch (_) {} }
    voice.source.disconnect();
    voice.gain.disconnect();
  }

  function preload(selected) {
    if (!context || !Object.keys(cues).length || loading.has(selected)) return;
    const pending = Object.entries(cues);
    const load = async () => {
      while (pending.length) {
        const [id, cue] = pending.shift();
        const key = selected + ':' + id;
        if (buffers.has(key)) continue;
        try {
          const response = await fetch(new URL('audio/' + cue.files[selected], base));
          if (!response.ok) throw new Error('effect unavailable');
          buffers.set(key, await context.decodeAudioData(await response.arrayBuffer()));
        } catch (_) { /* Python's mixer remains the fallback for this cue. */ }
      }
    };
    // Bound fetch/decode concurrency; decode completion never triggers playback.
    loading.set(selected, Promise.all(Array.from({length: 4}, load)));
  }

  function configure(selected, effectsVolume, uiVolume) {
    tier = ['ultra', 'high', 'sixteen-bit'].includes(selected) ? selected : 'ultra';
    buses.sfx = Math.max(0, Math.min(1, Number(effectsVolume) || 0));
    buses.ui = Math.max(0, Math.min(1, Number(uiVolume) || 0));
    for (const voice of voices) voice.gain.gain.value = buses[voice.cue.bus] * voice.cue.gain;
    preload(tier);
  }

  function play(id, selected, volume) {
    const cue = cues[id], buffer = buffers.get(selected + ':' + id);
    // -1: SDL fallback now; 0: deliberately suppressed; 1: started.
    if (!context || !cue || !buffer || context.state === 'closed') return -1;
    if (paused || context.state !== 'running' || volume <= 0) return 0;
    const now = context.currentTime;
    if (now - (lastPlayed.get(id) ?? -1000) < cue.cooldownMs / 1000) return 0;
    if (voices.filter(v => v.id === id).length >= cue.maxVoices) return 0;
    if (voices.length >= 8) {
      const yielding = voices.filter(v => v.cue.priority < cue.priority)
        .sort((a, b) => a.cue.priority - b.cue.priority)[0];
      if (!yielding) return 0;
      release(yielding, true);
    }
    const source = context.createBufferSource(), gain = context.createGain();
    source.buffer = buffer;
    gain.gain.value = Math.max(0, Math.min(1, volume));
    source.connect(gain); gain.connect(context.destination);
    const voice = {id, cue, source, gain};
    source.onended = () => release(voice);
    try { source.start(); } catch (_) { release(voice); return -1; }
    voices.push(voice); lastPlayed.set(id, now);
    if (debug) lastPlay = {cue: id, tier: selected,
      inputToRequestMs: lastKey === 'z' && ['jump', 'double-jump'].includes(id) ? +(performance.now() - lastInput).toFixed(2) : null,
      sourceStartDelayMs: 0, readyEffects: buffers.size, activeVoices: voices.length,
      baseLatencyMs: +(context.baseLatency * 1000).toFixed(2),
      outputLatencyMs: context.outputLatency === undefined ? null : +(context.outputLatency * 1000).toFixed(2)};
    if (debug) { recent.push(lastPlay); if (recent.length > 12) recent.shift(); }
    return 1;
  }

  function unlock() {
    if (paused) return;
    // Startup's Enter handler can consume the SDK's one-shot key listener.
    // Python also calls this bridge for gamepad input, so wake the independent
    // SDL music device even when the short-effect context is already running.
    const musicContext = typeof Module !== 'undefined' ? Module.SDL2?.audioContext : null;
    for (const device of [context, musicContext]) {
      if (device?.state === 'suspended') device.resume().catch(() => {});
    }
  }
  window.addEventListener('keydown', event => { if (debug) { lastInput = performance.now(); lastKey = event.key.toLowerCase(); } unlock(); }, true);
  window.addEventListener('pointerdown', unlock, true);
  window.omegaEffects = {
    configure, play, unlock, score, stopScore, scoreVolume,
    pause(value) {
      paused = !!value;
      if (!context) return;
      if (paused) context.suspend().catch(() => {}); else unlock();
    },
    stop() {
      stopScore();
      tracks.clear();
      for (const voice of [...voices]) release(voice, true);
    }
  };
  window.omegaEffectsAvailable = !!context;
  fetch(new URL('effects.json', base)).then(r => {
    if (!r.ok) throw new Error('effect manifest unavailable');
    return r.json();
  }).then(data => { cues = data; preload(tier); }).catch(() => {});

  if (debug) {
    const report = document.createElement('pre');
    report.id = 'omega-audio-debug';
    report.style = 'position:fixed;bottom:0;right:0;z-index:10000;background:#14151eee;color:#c0caf5;font:12px monospace;padding:10px;pointer-events:none';
    document.body.append(report);
    setInterval(() => {
      const sdl = typeof Module !== 'undefined' ? Module.SDL2 : null;
      const processor = sdl?.audio?.scriptProcessorNode;
      const snapshot = {backend: 'web-audio-effects', contextState: context?.state,
        readyEffects: buffers.size, sdlMusicContextState: sdl?.audioContext?.state || 'unavailable',
        sdlMusicBufferSamples: processor?.bufferSize,
        sdlMusicBufferMs: processor && sdl.audioContext ? +(1000 * processor.bufferSize / sdl.audioContext.sampleRate).toFixed(2) : null,
        score: active?.file, scoreError, scoreLevel: level, cachedTracks: tracks.size, lastPlay, recent};
      report.dataset.snapshot = JSON.stringify(snapshot);
      const jump = recent.filter(c => c.inputToRequestMs !== null).at(-1);
      report.textContent = 'Effects: ' + buffers.size + ' decoded · ' + (context?.state || 'unavailable') +
        '\nLast cue: ' + (lastPlay?.cue || 'none') + ' · ' + (lastPlay?.tier || tier) +
        '\nLatest jump request: ' + (jump ? jump.inputToRequestMs + ' ms' : 'waiting') +
        '\nAdded scheduling delay: 0 ms' +
        '\nScore: ' + (scoreError ? 'unavailable ' + scoreError : active?.file || 'idle') +
        '\nCredits device: ' + snapshot.sdlMusicContextState;
    }, 200);
  }
})();
