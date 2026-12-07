import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";
import { Eraser, Highlighter, StickyNote, Trash2, X } from "lucide-react";
import { MAX_NOTE } from "./mark-ranges";
import type { Anchor } from "./text-offsets";

type FloatingProps = {
  anchor: () => Anchor | null;
  className: string;
  role?: string;
  label?: string;
  id?: string;
  onKeyDown?: (e: KeyboardEvent<HTMLDivElement>) => void;
  children: ReactNode;
};

/** Fixed-position panel rendered in a portal so no scroll container clips it; always kept inside the viewport. */
function Floating({ anchor, className, children, label, ...rest }: FloatingProps) {
  const ref = useRef<HTMLDivElement>(null);
  const anchorRef = useRef(anchor);
  anchorRef.current = anchor;
  const place = useCallback(() => {
    const el = ref.current;
    const a = anchorRef.current();
    if (!el || !a) return;
    const margin = 8;
    const { offsetWidth: w, offsetHeight: h } = el;
    let top = a.bottom + 6;
    if (top + h > window.innerHeight - margin && a.top - h - 6 >= margin)
      top = a.top - h - 6;
    top = Math.max(margin, Math.min(top, window.innerHeight - h - margin));
    const left = Math.max(margin, Math.min(a.left, window.innerWidth - w - margin));
    el.style.top = top + "px";
    el.style.left = left + "px";
  }, []);
  useLayoutEffect(place);
  useEffect(() => {
    window.addEventListener("scroll", place, true);
    window.addEventListener("resize", place);
    return () => {
      window.removeEventListener("scroll", place, true);
      window.removeEventListener("resize", place);
    };
  }, [place]);
  return createPortal(
    <div
      ref={ref}
      className={className}
      aria-label={label}
      data-ann-popup=""
      style={{ position: "fixed", top: 0, left: 0 }}
      {...rest}
    >
      {children}
    </div>,
    document.body,
  );
}

function Btn({
  icon,
  label,
  onClick,
  menu,
  danger,
}: {
  icon: ReactNode;
  label: string;
  onClick: () => void;
  menu: boolean;
  danger?: boolean;
}) {
  return (
    <button
      type="button"
      role={menu ? "menuitem" : undefined}
      className={"ann-btn" + (danger ? " ann-danger" : "")}
      // Keep the native selection alive until the click registers.
      onMouseDown={(e) => e.preventDefault()}
      onClick={onClick}
    >
      {icon}
      <span>{label}</span>
    </button>
  );
}

export type BarProps = {
  anchor: () => Anchor | null;
  layout: "bar" | "menu";
  confirming: boolean;
  notice?: string;
  canHighlight: boolean;
  hasMarks: boolean;
  hasBlockMarks: boolean;
  hasNote: boolean;
  focusFirst: boolean;
  onHighlight: () => void;
  onNote: () => void;
  onClear: () => void;
  onAskClearAll: () => void;
  onClearAll: () => void;
  onCancel: () => void;
};

/** Highlight / note / clear actions; the same set is used for the floating toolbar and the context menu. */
export function AnnotationBar(p: BarProps) {
  const menu = p.layout === "menu";
  const focusRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (p.focusFirst)
      focusRef.current?.querySelector<HTMLElement>("button")?.focus({ preventScroll: true });
  }, [p.focusFirst, p.confirming]);
  function arrows(e: KeyboardEvent<HTMLDivElement>) {
    const keys = menu ? ["ArrowDown", "ArrowUp"] : ["ArrowRight", "ArrowLeft"];
    const i = keys.indexOf(e.key);
    if (i < 0) return;
    const buttons = [...e.currentTarget.querySelectorAll<HTMLElement>("button")];
    const at = buttons.indexOf(document.activeElement as HTMLElement);
    if (!buttons.length) return;
    e.preventDefault();
    buttons[(at + (i === 0 ? 1 : -1) + buttons.length) % buttons.length].focus();
  }
  return (
    <Floating
      anchor={p.anchor}
      className={"ann-panel " + (menu ? "ann-menu" : "ann-bar")}
      role={menu ? "menu" : "toolbar"}
      label="Công cụ tô sáng và ghi chú"
      onKeyDown={arrows}
    >
      <div ref={focusRef} className="ann-row">
        {p.confirming ? (
          <>
            <span className="ann-ask">Xóa toàn bộ tô sáng và ghi chú của đoạn này?</span>
            <Btn menu={menu} danger icon={<Trash2 size={16} />} label="Xóa" onClick={p.onClearAll} />
            <Btn menu={menu} icon={<X size={16} />} label="Hủy" onClick={p.onCancel} />
          </>
        ) : (
          <>
            {p.canHighlight && (
              <Btn menu={menu} icon={<Highlighter size={16} />} label="Tô sáng" onClick={p.onHighlight} />
            )}
            <Btn
              menu={menu}
              icon={<StickyNote size={16} />}
              label={p.hasNote ? "Sửa ghi chú" : "Ghi chú"}
              onClick={p.onNote}
            />
            {p.hasMarks && (
              <Btn menu={menu} icon={<Eraser size={16} />} label="Xóa tô" onClick={p.onClear} />
            )}
            {p.hasBlockMarks && (
              <Btn menu={menu} danger icon={<Trash2 size={16} />} label="Xóa tất cả" onClick={p.onAskClearAll} />
            )}
          </>
        )}
      </div>
      {p.notice && (
        <p className="ann-notice" role="status">
          {p.notice}
        </p>
      )}
    </Floating>
  );
}

/** Note popover: Enter saves, Shift+Enter inserts a newline, Esc cancels. */
export function NoteEditor({
  anchor,
  initial,
  onDirty,
  onSave,
  onCancel,
}: {
  anchor: () => Anchor | null;
  initial: string;
  /** Reports whether the text differs from the saved note, so the parent can keep the editor open on outside clicks. */
  onDirty: (dirty: boolean) => void;
  onSave: (note: string) => void;
  onCancel: () => void;
}) {
  const [value, setValue] = useState(initial);
  const left = MAX_NOTE - value.length;
  useEffect(() => {
    onDirty(value !== initial);
  }, [value, initial, onDirty]);
  useEffect(() => () => onDirty(false), [onDirty]);
  return (
    <Floating anchor={anchor} className="ann-panel ann-note" role="dialog" label="Ghi chú">
      <textarea
        autoFocus
        rows={3}
        value={value}
        maxLength={MAX_NOTE}
        placeholder="Nhập ghi chú… (Enter để lưu, Shift+Enter xuống dòng)"
        aria-label="Nội dung ghi chú"
        onFocus={(e) => e.currentTarget.setSelectionRange(value.length, value.length)}
        onChange={(e) => setValue(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault();
            onSave(value);
          } else if (e.key === "Escape") {
            e.preventDefault();
            onCancel();
          }
        }}
      />
      <div className="ann-note-foot">
        <span className="ann-count" aria-live="polite">
          {left <= 200 ? `Còn ${left} ký tự` : ""}
        </span>
        <button type="button" className="ann-btn" onClick={onCancel}>
          Hủy
        </button>
        <button type="button" className="ann-btn ann-primary" onClick={() => onSave(value)}>
          Lưu
        </button>
      </div>
    </Floating>
  );
}

/** Read-only tooltip with the full note, shown on hover or keyboard focus of a mark. */
export function NoteTooltip({
  id,
  note,
  anchor,
}: {
  id: string;
  note: string;
  anchor: Anchor;
}) {
  return (
    <Floating anchor={() => anchor} className="ann-tip" role="tooltip" id={id}>
      {note}
    </Floating>
  );
}
