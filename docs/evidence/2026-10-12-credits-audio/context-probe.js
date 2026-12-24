// Disposable instrumentation of public Web Audio APIs, loaded before the SDK.
(() => {
  const contexts = [], wrapped = new Map();
  for (const key of ['AudioContext', 'webkitAudioContext']) {
    const Base = window[key];
    if (!Base) continue;
    if (!wrapped.has(Base)) wrapped.set(Base, class extends Base {
      constructor(...args) {
        super(...args);
        contexts.push({context:this, meters:[], peak:0});
      }
    });
    window[key] = wrapped.get(Base);
  }
  const connect = AudioNode.prototype.connect;
  AudioNode.prototype.connect = function(destination, ...args) {
    const record = contexts.find(r => r.context === this.context);
    if (record && destination === record.context.destination) {
      const meter = record.context.createAnalyser();
      meter.fftSize = 2048;
      connect.call(this, meter, ...args);
      connect.call(meter, destination);
      record.meters.push({meter, samples:new Float32Array(2048), node:this.constructor.name});
      return destination;
    }
    return connect.call(this, destination, ...args);
  };
  setInterval(() => {
    const view = document.getElementById('omega-context-probe');
    if (!view) return;
    const snapshots = contexts.map((record, index) => {
      let rms = 0;
      for (const {meter,samples} of record.meters) {
        meter.getFloatTimeDomainData(samples);
        const level = Math.sqrt(samples.reduce((sum,x) => sum + x*x, 0) / samples.length);
        rms = Math.max(rms, level);
      }
      record.peak = Math.max(record.peak, rms);
      return {index, state:record.context.state, time:+record.context.currentTime.toFixed(2),
        sampleRate:record.context.sampleRate, rms:+rms.toFixed(6), peak:+record.peak.toFixed(6),
        outputs:record.meters.map(m => m.node)};
    });
    view.textContent = JSON.stringify(snapshots, null, 2);
  }, 250);
})();
