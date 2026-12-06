/** Decode any browser-recorded audio blob and re-encode it as mono 16-bit PCM WAV. */
export async function blobToWavFile(blob, name = 'recording.wav') {
  const ctx = new (window.AudioContext || window.webkitAudioContext)()
  try {
    const buffer = await ctx.decodeAudioData(await blob.arrayBuffer())
    const length = buffer.length
    const mono = new Float32Array(length)
    for (let c = 0; c < buffer.numberOfChannels; c++) {
      const data = buffer.getChannelData(c)
      for (let i = 0; i < length; i++) mono[i] += data[i] / buffer.numberOfChannels
    }

    const view = new DataView(new ArrayBuffer(44 + length * 2))
    const write = (offset, text) => [...text].forEach((ch, i) => view.setUint8(offset + i, ch.charCodeAt(0)))
    write(0, 'RIFF')
    view.setUint32(4, 36 + length * 2, true)
    write(8, 'WAVEfmt ')
    view.setUint32(16, 16, true)
    view.setUint16(20, 1, true) // PCM
    view.setUint16(22, 1, true) // mono
    view.setUint32(24, buffer.sampleRate, true)
    view.setUint32(28, buffer.sampleRate * 2, true)
    view.setUint16(32, 2, true)
    view.setUint16(34, 16, true)
    write(36, 'data')
    view.setUint32(40, length * 2, true)
    for (let i = 0; i < length; i++) {
      const s = Math.max(-1, Math.min(1, mono[i]))
      view.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true)
    }
    return new File([view], name, { type: 'audio/wav' })
  } finally {
    ctx.close()
  }
}
