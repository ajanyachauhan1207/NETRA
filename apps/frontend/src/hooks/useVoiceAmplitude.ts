import { useCallback, useEffect, useRef, useState } from 'react';
import { sharedAnimationEngine } from '../engine/AnimationEngine';

export function useVoiceAmplitude(onTranscript?: (text: string) => void) {
  const [listening, setListening] = useState(false);
  const [amplitude, setAmplitude] = useState(0);
  const rafRef = useRef(0);
  const streamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const recRef = useRef<any>(null);

  const stop = useCallback(() => {
    setListening(false);
    setAmplitude(0);
    sharedAnimationEngine.voiceAmplitude = 0;
    cancelAnimationFrame(rafRef.current);
    streamRef.current?.getTracks().forEach((t) => t.stop());
    streamRef.current = null;
    audioCtxRef.current?.close().catch(() => {});
    audioCtxRef.current = null;
    try {
      recRef.current?.stop();
    } catch {
      // ignore
    }
    recRef.current = null;
  }, []);

  const start = useCallback(async (): Promise<boolean> => {
    if (listening) {
      stop();
      return false;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const ctx = new AudioCtx();
      audioCtxRef.current = ctx;
      const src = ctx.createMediaStreamSource(stream);
      const analyser = ctx.createAnalyser();
      analyser.fftSize = 256;
      src.connect(analyser);
      const buf = new Uint8Array(analyser.frequencyBinCount);

      setListening(true);

      const sample = () => {
        analyser.getByteFrequencyData(buf);
        let sum = 0;
        for (let i = 0; i < buf.length; i++) sum += buf[i];
        const norm = Math.min(1, sum / (buf.length * 110));
        setAmplitude(norm);
        sharedAnimationEngine.voiceAmplitude = norm;
        rafRef.current = requestAnimationFrame(sample);
      };
      rafRef.current = requestAnimationFrame(sample);

      // Optional Web Speech API dictation alongside Web Audio amplitude
      const SpeechRec =
        (window as unknown as { SpeechRecognition?: new () => any; webkitSpeechRecognition?: new () => any })
          .SpeechRecognition ||
        (window as unknown as { webkitSpeechRecognition?: new () => any }).webkitSpeechRecognition;
      if (SpeechRec && onTranscript) {
        const rec = new SpeechRec();
        rec.lang = 'en-US';
        rec.interimResults = false;
        rec.onresult = (e: any) => {
          const text = e?.results?.[0]?.[0]?.transcript || '';
          if (text) onTranscript(text);
        };
        rec.onend = () => stop();
        recRef.current = rec;
        rec.start();
      }
      return true;
    } catch {
      stop();
      return false;
    }
  }, [listening, onTranscript, stop]);

  useEffect(() => stop, [stop]);

  return { listening, amplitude, start, stop };
}
