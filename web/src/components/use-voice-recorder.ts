import { useCallback, useEffect, useRef, useState } from 'react';
import { api, ApiError } from '../services/api-client';

export type RecorderPhase = 'idle' | 'recording' | 'transcribing';

const MIME_CANDIDATES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4', 'audio/ogg;codecs=opus'];

/** null when this browser/page can record, otherwise the Vietnamese reason shown to the learner. */
export function recordingUnavailableReason(): string | null {
  if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
    return 'Trình duyệt này chưa hỗ trợ ghi âm (cần HTTPS hoặc localhost). Bạn vẫn có thể gõ câu trả lời.';
  }
  return null;
}

function micErrorMessage(e: unknown): string {
  const name = e instanceof DOMException ? e.name : '';
  if (name === 'NotAllowedError' || name === 'SecurityError') return 'Chưa được cấp quyền dùng micro. Hãy cho phép micro rồi thử lại, hoặc gõ câu trả lời.';
  if (name === 'NotFoundError' || name === 'OverconstrainedError') return 'Không tìm thấy micro. Hãy kiểm tra thiết bị hoặc gõ câu trả lời.';
  return 'Không bắt đầu ghi âm được. Bạn vẫn có thể gõ câu trả lời.';
}

/** Record one answer, send it to the server for transcription and hand the text back.
 *  Audio stays in memory (never saved by the browser); the mic is released on stop and unmount. */
export function useVoiceRecorder(maxSeconds: number, onTranscript: (text: string) => void) {
  const [phase, setPhase] = useState<RecorderPhase>('idle');
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const recorder = useRef<MediaRecorder | null>(null);
  const stream = useRef<MediaStream | null>(null);
  const mounted = useRef(true);
  const onText = useRef(onTranscript);
  onText.current = onTranscript;

  const release = useCallback(() => {
    stream.current?.getTracks().forEach((t) => t.stop());
    stream.current = null;
  }, []);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      recorder.current?.state === 'recording' && recorder.current.stop();
      release();
    };
  }, [release]);

  useEffect(() => {
    if (phase !== 'recording') return;
    const t = setInterval(() => setElapsed((s) => s + 1), 1000);
    return () => clearInterval(t);
  }, [phase]);

  const stop = useCallback(() => {
    if (recorder.current?.state === 'recording') recorder.current.stop();
  }, []);

  useEffect(() => {
    if (phase === 'recording' && elapsed >= maxSeconds) stop();
  }, [phase, elapsed, maxSeconds, stop]);

  const start = useCallback(async () => {
    setError(null);
    let media: MediaStream;
    try {
      media = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      if (mounted.current) setError(micErrorMessage(e));
      return;
    }
    if (!mounted.current) {
      media.getTracks().forEach((t) => t.stop());
      return;
    }
    const mimeType = MIME_CANDIDATES.find((m) => MediaRecorder.isTypeSupported(m));
    const rec = new MediaRecorder(media, mimeType ? { mimeType } : undefined);
    const chunks: Blob[] = [];
    rec.ondataavailable = (e) => e.data.size > 0 && chunks.push(e.data);
    rec.onstop = async () => {
      release();
      if (!mounted.current) return;
      const blob = new Blob(chunks, { type: rec.mimeType || mimeType || 'audio/webm' });
      if (blob.size === 0) {
        setPhase('idle');
        setError('Không thu được âm thanh. Hãy thử lại hoặc gõ câu trả lời.');
        return;
      }
      setPhase('transcribing');
      try {
        const { text } = await api.transcribeSpeech(blob);
        if (mounted.current) onText.current(text);
      } catch (e) {
        if (mounted.current) setError(e instanceof ApiError ? e.detail : 'Không chuyển được giọng nói thành văn bản.');
      }
      if (mounted.current) setPhase('idle');
    };
    stream.current = media;
    recorder.current = rec;
    setElapsed(0);
    rec.start();
    setPhase('recording');
  }, [release]);

  return { phase, elapsed, error, start, stop };
}
