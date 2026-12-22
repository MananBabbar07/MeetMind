class PcmResamplerProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.targetRate = 16000;
    this.buffer = [];
    this.chunkSize = 4096;
  }

  process(inputs) {
    const input = inputs[0];
    if (!input || !input[0]) {
      return true;
    }
    const channelData = input[0];
    const ratio = sampleRate / this.targetRate;
    const outLength = Math.max(1, Math.floor(channelData.length / ratio));
    for (let i = 0; i < outLength; i += 1) {
      const idx = Math.min(channelData.length - 1, Math.floor(i * ratio));
      const clamped = Math.max(-1, Math.min(1, channelData[idx]));
      this.buffer.push(clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff);
    }
    while (this.buffer.length >= this.chunkSize) {
      const slice = this.buffer.splice(0, this.chunkSize);
      const pcm = Int16Array.from(slice);
      this.port.postMessage(pcm, [pcm.buffer]);
    }
    return true;
  }
}

registerProcessor("pcm-resampler-processor", PcmResamplerProcessor);
