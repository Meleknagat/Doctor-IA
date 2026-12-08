// MEDVERSE microphone tap: forwards raw PCM frames to the main thread (VAD + WAV encoding happen there).
class Tap extends AudioWorkletProcessor {
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (ch) this.port.postMessage(ch.slice(0));
    return true;
  }
}
registerProcessor('mv-tap', Tap);
