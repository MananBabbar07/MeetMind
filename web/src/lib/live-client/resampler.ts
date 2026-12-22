export function downsampleToPcm16(
  input: Float32Array,
  inputSampleRate: number,
  targetSampleRate = 16000,
): Int16Array {
  if (input.length === 0) {
    return new Int16Array(0);
  }
  if (inputSampleRate === targetSampleRate) {
    const out = new Int16Array(input.length);
    for (let i = 0; i < input.length; i += 1) {
      const sample = Math.max(-1, Math.min(1, input[i] ?? 0));
      out[i] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
    }
    return out;
  }
  const ratio = inputSampleRate / targetSampleRate;
  const outLength = Math.max(1, Math.floor(input.length / ratio));
  const out = new Int16Array(outLength);
  for (let i = 0; i < outLength; i += 1) {
    const start = Math.floor(i * ratio);
    const end = Math.min(input.length, Math.max(start + 1, Math.floor((i + 1) * ratio)));
    let sum = 0;
    for (let j = start; j < end; j += 1) {
      sum += input[j] ?? 0;
    }
    const avg = Math.max(-1, Math.min(1, sum / (end - start)));
    out[i] = avg < 0 ? avg * 0x8000 : avg * 0x7fff;
  }
  return out;
}
