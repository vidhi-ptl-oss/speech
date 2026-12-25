import React, { useEffect, useRef, useState } from 'react';
import WaveSurfer from 'wavesurfer.js';
import { Pause, Play, RotateCcw, Volume2 } from 'lucide-react';
import { formatDuration } from '../utils/format';

interface WaveformPlayerProps {
  url?: string | null;
  blob?: Blob | null;
  title?: string;
  height?: number;
  waveColor?: string;
  progressColor?: string;
}

export const WaveformPlayer: React.FC<WaveformPlayerProps> = ({
  url,
  blob,
  title,
  height = 76,
  waveColor = '#CBD5E1',
  progressColor = '#7C3AED',
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const wsRef = useRef<WaveSurfer | null>(null);
  const [playing, setPlaying] = useState(false);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;
    if (!url && !blob) return;

    setReady(false);
    setPlaying(false);
    setError(null);
    setCurrentTime(0);

    let objectUrl: string | null = null;
    const targetUrl = blob ? (objectUrl = URL.createObjectURL(blob)) : url!;

    const ws = WaveSurfer.create({
      container: containerRef.current,
      height,
      waveColor,
      progressColor,
      cursorColor: '#0F172A',
      barWidth: 2,
      barGap: 2,
      barRadius: 2,
      normalize: true,
    });

    ws.on('ready', () => {
      setDuration(ws.getDuration());
      setReady(true);
    });
    ws.on('timeupdate', (t) => setCurrentTime(t));
    ws.on('play', () => setPlaying(true));
    ws.on('pause', () => setPlaying(false));
    ws.on('finish', () => setPlaying(false));
    ws.on('error', () => setError('Unable to decode waveform preview for this audio file.'));

    ws.load(targetUrl);
    wsRef.current = ws;

    return () => {
      ws.destroy();
      wsRef.current = null;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [url, blob, height, waveColor, progressColor]);

  const togglePlay = () => wsRef.current?.playPause();
  const restart = () => {
    if (!wsRef.current) return;
    wsRef.current.seekTo(0);
    wsRef.current.play();
  };

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
      {title && (
        <div className="mb-2.5 flex items-center justify-between text-xs font-medium text-slate-600">
          <span className="flex items-center gap-1.5 truncate">
            <Volume2 className="h-3.5 w-3.5 text-brand-purple shrink-0" />
            <span className="truncate">{title}</span>
          </span>
          <span className="tabular-nums text-slate-500">
            {formatDuration(currentTime)} / {formatDuration(duration)}
          </span>
        </div>
      )}
      {error ? (
        <p className="text-xs text-amber-700 py-3">{error}</p>
      ) : (
        <div ref={containerRef} className="w-full" />
      )}
      <div className="mt-3 flex items-center gap-2">
        <button
          type="button"
          onClick={togglePlay}
          disabled={!ready}
          className="inline-flex items-center gap-1.5 rounded-lg bg-navy-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-navy-800 disabled:opacity-40"
        >
          {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
          {playing ? 'Pause' : 'Play'}
        </button>
        <button
          type="button"
          onClick={restart}
          disabled={!ready}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
          title="Restart playback"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          Restart
        </button>
        {!title && (
          <span className="ml-auto text-xs tabular-nums text-slate-500">
            {formatDuration(currentTime)} / {formatDuration(duration)}
          </span>
        )}
      </div>
    </div>
  );
};
