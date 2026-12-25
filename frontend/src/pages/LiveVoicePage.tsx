import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Loader2, Mic, Pause, Play, Sparkles, Square, Trash2 } from 'lucide-react';
import { useAnalysis } from '../hooks/useAnalysisContext';
import { useToast } from '../hooks/useToast';
import { AlertBanner } from '../components/UI';
import { WaveformPlayer } from '../components/WaveformPlayer';
import { formatDuration } from '../utils/format';

type RecState = 'idle' | 'recording' | 'paused' | 'stopped';

export const LiveVoicePage: React.FC = () => {
  const { runFullPipeline } = useAnalysis();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [recState, setRecState] = useState<RecState>('idle');
  const [elapsedSec, setElapsedSec] = useState(0);
  const [audioBlob, setAudioBlob] = useState<Blob | null>(null);
  const [volumeLevel, setVolumeLevel] = useState(0);
  const [micError, setMicError] = useState<string | null>(null);
  const [language, setLanguage] = useState<string>('auto');
  const [processingStage, setProcessingStage] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<number | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const rafRef = useRef<number | null>(null);

  const stopVisualizer = () => {
    if (rafRef.current) cancelAnimationFrame(rafRef.current);
    rafRef.current = null;
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    analyserRef.current = null;
    setVolumeLevel(0);
  };

  const stopStream = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
  };

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current);
      stopVisualizer();
      stopStream();
    };
  }, []);

  const drawWaveform = () => {
    const analyser = analyserRef.current;
    const canvas = canvasRef.current;
    if (!analyser || !canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);

    const render = () => {
      rafRef.current = requestAnimationFrame(render);
      analyser.getByteTimeDomainData(dataArray);

      let sumSq = 0;
      for (let i = 0; i < bufferLength; i++) {
        const v = (dataArray[i] - 128) / 128;
        sumSq += v * v;
      }
      const rms = Math.sqrt(sumSq / bufferLength);
      setVolumeLevel(Math.min(100, Math.round(rms * 240)));

      ctx.fillStyle = '#0F172A';
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      ctx.lineWidth = 2.5;
      ctx.strokeStyle = '#8B5CF6';
      ctx.beginPath();

      const sliceWidth = canvas.width / bufferLength;
      let x = 0;
      for (let i = 0; i < bufferLength; i++) {
        const v = dataArray[i] / 128.0;
        const y = (v * canvas.height) / 2;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
        x += sliceWidth;
      }
      ctx.lineTo(canvas.width, canvas.height / 2);
      ctx.stroke();
    };
    render();
  };

  const startRecording = async () => {
    setMicError(null);
    setAudioBlob(null);
    chunksRef.current = [];
    setElapsedSec(0);

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      streamRef.current = stream;

      const audioCtx = new AudioContext();
      const source = audioCtx.createMediaStreamSource(stream);
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 1024;
      source.connect(analyser);
      audioCtxRef.current = audioCtx;
      analyserRef.current = analyser;

      const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : MediaRecorder.isTypeSupported('audio/webm')
          ? 'audio/webm'
          : '';
      const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);

      recorder.ondataavailable = (evt) => {
        if (evt.data.size > 0) chunksRef.current.push(evt.data);
      };
      recorder.onstop = () => {
        const type = recorder.mimeType || 'audio/webm';
        const blob = new Blob(chunksRef.current, { type });
        setAudioBlob(blob);
        stopVisualizer();
        stopStream();
      };

      recorder.start(250);
      mediaRecorderRef.current = recorder;
      setRecState('recording');

      timerRef.current = window.setInterval(() => setElapsedSec((s) => s + 1), 1000);
      drawWaveform();
    } catch (err) {
      setMicError(
        err instanceof Error
          ? `Microphone access denied or unavailable: ${err.message}`
          : 'Could not access microphone. Please allow browser permissions.',
      );
    }
  };

  const pauseRecording = () => {
    if (mediaRecorderRef.current?.state === 'recording') {
      mediaRecorderRef.current.pause();
      if (timerRef.current) window.clearInterval(timerRef.current);
      setRecState('paused');
    }
  };

  const resumeRecording = () => {
    if (mediaRecorderRef.current?.state === 'paused') {
      mediaRecorderRef.current.resume();
      timerRef.current = window.setInterval(() => setElapsedSec((s) => s + 1), 1000);
      setRecState('recording');
    }
  };

  const stopRecording = () => {
    if (timerRef.current) window.clearInterval(timerRef.current);
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop();
    }
    setRecState('stopped');
  };

  const discardRecording = () => {
    setAudioBlob(null);
    setElapsedSec(0);
    setRecState('idle');
    setMicError(null);
  };

  const handleAnalyze = async () => {
    if (!audioBlob) return;
    const ext = audioBlob.type.includes('ogg') ? 'ogg' : 'webm';
    const file = new File([audioBlob], `live-recording-${Date.now()}.${ext}`, {
      type: audioBlob.type || 'audio/webm',
    });
    try {
      setProcessingStage('Uploading recording...');
      await runFullPipeline(file, 'recording', language === 'auto' ? null : language, (stage) => {
        setProcessingStage(stage);
      });
      showToast('Live voice analysis completed!', 'success');
      navigate('/hybrid');
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Voice analysis failed.', 'error');
    } finally {
      setProcessingStage(null);
    }
  };

  const qualityLabel =
    volumeLevel > 75 ? 'Loud / Near Clip' : volumeLevel > 20 ? 'Optimal' : volumeLevel > 5 ? 'Soft' : 'Quiet';

  return (
    <div className="space-y-6 max-w-4xl">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Live Voice Recording &amp; Analysis</h2>
        <p className="text-sm text-slate-500">
          Capture audio directly from your microphone, inspect the live waveform, and run the complete ASR + emotion pipeline.
        </p>
      </div>

      {micError && (
        <AlertBanner variant="error" title="Microphone Permission Error">
          {micError}
        </AlertBanner>
      )}

      <div className="card-surface p-6 space-y-6">
        {/* Status Bar */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <span
              className={`h-3 w-3 rounded-full ${
                recState === 'recording'
                  ? 'bg-red-500 animate-pulse'
                  : recState === 'paused'
                    ? 'bg-amber-500'
                    : recState === 'stopped'
                      ? 'bg-emerald-500'
                      : 'bg-slate-300'
              }`}
            />
            <span className="text-sm font-semibold text-slate-800 capitalize">
              {recState === 'idle' ? 'Ready to record' : recState}
            </span>
          </div>
          <div className="flex items-center gap-6 text-sm">
            <div>
              <span className="text-xs text-slate-500 block">Duration</span>
              <span className="font-mono font-bold text-slate-900">{formatDuration(elapsedSec)}</span>
            </div>
            <div>
              <span className="text-xs text-slate-500 block">Input Level</span>
              <span className="font-semibold text-slate-900">{qualityLabel}</span>
            </div>
          </div>
        </div>

        {/* Live Waveform Canvas */}
        <div className="overflow-hidden rounded-xl border border-slate-800 bg-navy-900">
          <canvas ref={canvasRef} width={860} height={150} className="w-full h-36 block" />
        </div>

        {/* Controls */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2.5">
            {recState === 'idle' && (
              <button onClick={startRecording} className="btn-primary">
                <Mic className="h-4 w-4" />
                Start Recording
              </button>
            )}
            {recState === 'recording' && (
              <>
                <button onClick={pauseRecording} className="btn-secondary">
                  <Pause className="h-4 w-4" />
                  Pause
                </button>
                <button onClick={stopRecording} className="btn-danger">
                  <Square className="h-4 w-4" />
                  Stop Recording
                </button>
              </>
            )}
            {recState === 'paused' && (
              <>
                <button onClick={resumeRecording} className="btn-primary">
                  <Play className="h-4 w-4" />
                  Resume
                </button>
                <button onClick={stopRecording} className="btn-danger">
                  <Square className="h-4 w-4" />
                  Stop
                </button>
              </>
            )}
            {recState === 'stopped' && audioBlob && (
              <>
                <button onClick={startRecording} className="btn-secondary" disabled={Boolean(processingStage)}>
                  <Mic className="h-4 w-4" />
                  Record Again
                </button>
                <button onClick={discardRecording} className="btn-secondary" disabled={Boolean(processingStage)}>
                  <Trash2 className="h-4 w-4" />
                  Discard
                </button>
              </>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {[
              { code: 'auto', label: '🌐 Auto' },
              { code: 'en', label: '🇬🇧 English' },
              { code: 'hi', label: '🇮🇳 हिन्दी' },
              { code: 'gu', label: '🇮🇳 ગુજરાતી' },
            ].map((l) => (
              <button
                key={l.code}
                type="button"
                onClick={() => setLanguage(l.code)}
                disabled={Boolean(processingStage)}
                className={`rounded-full px-3 py-1 text-xs font-bold transition ${
                  language === l.code
                    ? 'bg-gradient-to-r from-violet-500 to-pink-500 text-white'
                    : 'bg-purple-50 text-violet-700 hover:bg-purple-100'
                }`}
              >
                {l.label}
              </button>
            ))}
          </div>
        </div>

        {/* Recorded Playback & Analyze */}
        {audioBlob && (
          <div className="space-y-4 pt-4 border-t border-slate-100">
            <WaveformPlayer blob={audioBlob} title="Recorded Audio Preview" />
            <div className="flex items-center justify-end">
              <button
                onClick={handleAnalyze}
                disabled={Boolean(processingStage)}
                className="btn-primary px-6"
              >
                {processingStage ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    {processingStage}
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4" />
                    Analyze Voice
                  </>
                )}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
