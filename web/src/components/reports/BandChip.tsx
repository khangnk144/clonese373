import React from 'react';
import { Info } from 'lucide-react';
import type { BandSource } from '../../types/reports';
import { ESTIMATE_DISCLAIMER, formatBand, SOURCE_SHORT, SOURCE_STYLE } from './report-labels';

/** A band is never shown without its source label; a pending or rejected score shows no number. */
export const BandChip: React.FC<{ band: number | null; source: BandSource }> = ({ band, source }) => (
  <span
    className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${SOURCE_STYLE[source]}`}
  >
    {band !== null && <span className="text-sm font-bold tabular-nums">{formatBand(band)}</span>}
    <span>{SOURCE_SHORT[source]}</span>
  </span>
);

export const Disclaimer: React.FC<{ text?: string }> = ({ text }) => (
  <p role="note" className="flex items-start gap-1.5 text-xs text-[#75606F]">
    <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
    <span>{text ?? ESTIMATE_DISCLAIMER}.</span>
  </p>
);

export const ErrorNote: React.FC<{ message: string | null }> = ({ message }) =>
  message ? (
    <p role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-700">
      {message}
    </p>
  ) : null;
