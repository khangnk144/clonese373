import React, { useState } from 'react';
import { Loader2, Trash2 } from 'lucide-react';
import { ApiError } from '../../services/api-client';
import { placementApi } from '../../services/placementApi';
import { ConfirmDialog } from './ConfirmDialog';
import { describeError } from './placementLabels';

interface Props {
  attemptId: string;
  /** Called after the server deleted the attempt (or it no longer exists): clears local state, back to intro. */
  onDeleted: () => void;
}

type DeleteError = { message: string; gone: boolean } | null;

/** "Xóa kết quả": irreversible DELETE of the attempt, its answers and trace on the server. */
export const PlacementDeleteResult: React.FC<Props> = ({ attemptId, onDeleted }) => {
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<DeleteError>(null);

  const remove = async () => {
    setConfirming(false);
    setDeleting(true);
    setError(null);
    try {
      await placementApi.remove(attemptId);
      onDeleted();
    } catch (e) {
      setDeleting(false);
      if (e instanceof ApiError && e.status === 404) {
        setError({ message: 'Kết quả này không còn trên máy chủ (có thể đã bị xóa trước đó).', gone: true });
      } else {
        setError({ message: describeError(e).message, gone: false });
      }
    }
  };

  return (
    <div className="uc01-delete">
      <button type="button" className="uc01-btn uc01-btn-danger-ghost" onClick={() => setConfirming(true)} disabled={deleting}>
        {deleting ? <Loader2 size={16} className="uc01-spin animate-spin" aria-hidden="true" /> : <Trash2 size={16} aria-hidden="true" />}
        {deleting ? 'Đang xóa…' : 'Xóa kết quả'}
      </button>
      <div role="status" aria-live="polite">
        {error && (
          <p className="uc01-inline-error">
            <span>{error.message}</span>
            {error.gone ? (
              <button type="button" className="uc01-btn uc01-btn-ghost" onClick={onDeleted}>
                Về trang giới thiệu
              </button>
            ) : (
              <button type="button" className="uc01-btn uc01-btn-ghost" onClick={remove}>
                Thử lại
              </button>
            )}
          </p>
        )}
      </div>

      {confirming && (
        <ConfirmDialog
          title="Xóa kết quả kiểm tra đầu vào?"
          onClose={() => setConfirming(false)}
          actions={[
            { label: 'Giữ kết quả', onClick: () => setConfirming(false), variant: 'ghost' },
            { label: 'Xóa vĩnh viễn', onClick: remove, variant: 'danger' },
          ]}
        >
          <p>Bài làm, kết quả và lộ trình độ khó của lần kiểm tra này sẽ bị xóa khỏi máy chủ.</p>
          <p className="uc01-dialog-warn">Thao tác này không thể hoàn tác.</p>
        </ConfirmDialog>
      )}
    </div>
  );
};
