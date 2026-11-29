import React from 'react';
import type { BandSource } from '../../types/reports';
import { ESTIMATE_DISCLAIMER, formatBand, SOURCE_SHORT, SOURCE_STYLE } from './report-labels';

/** A band is never shown without its source label; a pending or rejected score shows no number. */
export const BandChip: React.FC<{ band: number | null; source: BandSource }> = ({ band, source }) => (
  <span
    className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-bold ${SOURCE_STYLE[source]}`}
  >
    {band !== null && <span className="font-mono text-sm">{formatBand(band)}</span>}
    <span>{SOURCE_SHORT[source]}</span>
  </span>
);

export const Disclaimer: React.FC<{ text?: string }> = ({ text }) => (
  <p role="note" className="rounded-xl border border-[#F2D9A0] bg-[#FFF9EA] px-3 py-2 text-xs text-[#6B4E00]">
    {text ?? ESTIMATE_DISCLAIMER}.
  </p>
);

export const ErrorNote: React.FC<{ message: string | null }> = ({ message }) =>
  message ? (
    <p role="alert" className="rounded-xl border border-[#F5BFC8] bg-[#FFE9EC] px-3 py-2 text-xs text-[#A12B3F]">
      {message}
    </p>
  ) : null;
