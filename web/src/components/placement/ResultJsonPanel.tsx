import React, { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import type { PlacementResultEnvelope } from '../../types/placement';

export const ResultJsonPanel: React.FC<{ envelope: PlacementResultEnvelope }> = ({ envelope }) => {
  const [copy, setCopy] = useState<'idle' | 'ok' | 'fail'>('idle');
  const json = JSON.stringify(envelope, null, 2);

  const onCopy = async () => {
    try {
      await navigator.clipboard.writeText(json);
      setCopy('ok');
    } catch {
      setCopy('fail');
    }
  };

  return (
    <details className="uc01-panel uc01-details">
      <summary>Thông tin kỹ thuật (JSON, run_id)</summary>
      <p className="uc01-hint">
        run_id: <code>{envelope.run_id}</code> · attempt_id: <code>{envelope.attempt_id}</code> · trạng thái: {envelope.status}
      </p>
      <button type="button" className="uc01-btn uc01-btn-ghost" onClick={onCopy}>
        {copy === 'ok' ? <Check size={16} aria-hidden="true" /> : <Copy size={16} aria-hidden="true" />}
        {copy === 'ok' ? 'Đã sao chép' : 'Sao chép JSON'}
      </button>
      <span role="status" className="uc01-hint">
        {copy === 'fail' ? ' Không sao chép được, hãy chọn và sao chép thủ công.' : ''}
      </span>
      <pre className="uc01-json" tabIndex={0}>
        {json}
      </pre>
    </details>
  );
};
