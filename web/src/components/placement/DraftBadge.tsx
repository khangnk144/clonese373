import React from 'react';

export const DRAFT_BADGE_TEXT = 'Đề nháp — chưa được nhóm duyệt';

/** Shown when the server says some items used by this test have no recorded approval. */
export const DraftBadge: React.FC<{ show?: boolean }> = ({ show }) =>
  show ? (
    <span className="uc01-draft-badge" role="note" title="Một số câu hỏi chưa được người duyệt xác nhận; điểm chỉ để tham khảo.">
      {DRAFT_BADGE_TEXT}
    </span>
  ) : null;
