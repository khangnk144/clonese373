import { useCallback, useEffect, useId, useMemo, useRef, useState, type MouseEvent as ReactMouseEvent, type ReactNode } from "react";
import {
  MAX_MARKS,
  addHighlight,
  clearAll,
  clearRange,
  marksIn,
  noteFor,
  normalizeBlock,
  setNote,
  type Mark,
} from "./mark-ranges";
import { anchorOf, readSelection, type Anchor } from "./text-offsets";
import { AnnotationBar, NoteEditor, NoteTooltip } from "./AnnotationPopups";

export type { Mark } from "./mark-ranges";

type Ui = {
  mode: "bar" | "menu" | "note";
  start: number;
  end: number;
  /** "mark" = opened from an existing mark, so no re-selection is needed. */
  from: "selection" | "mark";
  keyboard?: boolean;
  confirming?: boolean;
  notice?: string;
  point?: Anchor;
};
type Tip = { start: number; note: string; anchor: Anchor };

const LIMIT_NOTICE = `Đã đạt giới hạn ${MAX_MARKS} đoạn tô/ghi chú. Hãy xóa bớt trước khi thêm.`;

export function AnnotatedText({
  text,
  target,
  marks,
  change,
}: {
  text: string;
  target: string;
  marks: Mark[];
  change: (m: Mark[]) => void;
}) {
  const root = useRef<HTMLDivElement>(null);
  const uid = useId();
  const [ui, setUi] = useState<Ui | null>(null);
  const [tip, setTip] = useState<Tip | null>(null);
  const local = useMemo(() => normalizeBlock(marks, target, text.length), [marks, target, text]);
  const latest = useRef({ ui, text });
  latest.current = { ui, text };
  // True while the note editor holds text that is not saved yet; outside clicks must not discard it.
  const dirty = useRef(false);
  const setDirty = useCallback((d: boolean) => {
    dirty.current = d;
  }, []);

  const locked = () => latest.current.ui?.mode === "note" && dirty.current;

  function close(refocus = false) {
    const from = latest.current.ui;
    setUi(null);
    if (refocus && from?.from === "mark")
      requestAnimationFrame(() => {
        const el = root.current;
        if (!el) return;
        // The mark may be gone (cleared) or moved (merged): fall back to the next mark, then to the block itself.
        const all = [...el.querySelectorAll<HTMLElement>("[data-start]")];
        const target =
          all.find((m) => Number(m.dataset.start) === from.start) ??
          all.find((m) => Number(m.dataset.start) > from.start);
        (target ?? el).focus({ preventScroll: true });
      });
  }

  // Selection capture: listen on the document so a drag that ends outside the block still counts.
  useEffect(() => {
    function capture(e: Event) {
      if (latest.current.ui?.mode === "note" && dirty.current) return;
      if ((e.target as Element | null)?.closest?.("[data-ann-popup]")) return;
      const el = root.current;
      const range = el && readSelection(el, latest.current.text);
      if (!range) return;
      setTip(null);
      setUi({ mode: "bar", start: range[0], end: range[1], from: "selection" });
    }
    // Only a gesture that started inside this block counts, so a stale selection never re-opens the toolbar on unrelated clicks (answer radios, inputs).
    let armed = false;
    const arm = (e: Event) => {
      armed = !!root.current?.contains(e.target as Node);
    };
    const up = (e: Event) => {
      if (armed) capture(e);
      armed = false;
    };
    const touch = (e: Event) => {
      const go = armed;
      armed = false;
      if (go) window.setTimeout(() => capture(e), 60);
    };
    document.addEventListener("mousedown", arm, true);
    document.addEventListener("touchstart", arm, true);
    const key = (e: globalThis.KeyboardEvent) => {
      // A stale passage selection must not re-open the toolbar while the user works in answer controls.
      if ((e.target as Element | null)?.closest?.("input,textarea,select,button")) return;
      if (e.shiftKey || e.key === "Shift") capture(e);
    };
    document.addEventListener("mouseup", up);
    document.addEventListener("touchend", touch);
    document.addEventListener("keyup", key);
    return () => {
      document.removeEventListener("mousedown", arm, true);
      document.removeEventListener("touchstart", arm, true);
      document.removeEventListener("mouseup", up);
      document.removeEventListener("touchend", touch);
      document.removeEventListener("keyup", key);
    };
  }, []);

  // Click outside / Esc closes the toolbar, menu and note popover.
  useEffect(() => {
    if (!ui) return;
    const down = (e: MouseEvent) => {
      const t = e.target as Element | null;
      if (t?.closest?.("[data-ann-popup]")) return;
      if (locked()) return;
      setUi(null);
    };
    const esc = (e: globalThis.KeyboardEvent) => {
      if (e.key === "Escape") close(true);
    };
    document.addEventListener("mousedown", down);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("mousedown", down);
      document.removeEventListener("keydown", esc);
    };
  }, [!!ui]);

  useEffect(() => {
    if (!tip) return;
    const hide = () => setTip(null);
    window.addEventListener("scroll", hide, true);
    return () => window.removeEventListener("scroll", hide, true);
  }, [!!tip]);

  function commit(next: Mark[]) {
    if (next.length > MAX_MARKS && next.length > marks.length) {
      setUi((u) => u && { ...u, confirming: false, notice: LIMIT_NOTICE });
      return;
    }
    change(next);
    window.getSelection()?.removeAllRanges();
    close(true);
  }

  function openMark(m: Mark, keyboard: boolean) {
    if (locked()) return;
    setTip(null);
    setUi({ mode: "bar", start: m.start, end: m.end, from: "mark", keyboard });
  }

  function onContextMenu(e: ReactMouseEvent) {
    const el = root.current;
    if (!el || locked()) return;
    const sel = readSelection(el, text);
    const hit = (e.target as Element).closest<HTMLElement>("[data-start]");
    const range: [number, number] | null = sel ?? (hit ? [Number(hit.dataset.start), Number(hit.dataset.end)] : null);
    if (!range) return;
    e.preventDefault();
    setTip(null);
    setUi({
      mode: "menu",
      start: range[0],
      end: range[1],
      from: sel ? "selection" : "mark",
      keyboard: true,
      point: { left: e.clientX, top: e.clientY, bottom: e.clientY },
    });
  }

  const nodes: ReactNode[] = [];
  let last = 0;
  for (const m of local) {
    nodes.push(text.slice(last, m.start));
    const noteId = `${uid}-n${m.start}`;
    nodes.push(
      <mark
        key={m.start}
        className={"ann-mark" + (m.note ? " ann-has-note" : "")}
        data-start={m.start}
        data-end={m.end}
        tabIndex={0}
        aria-describedby={m.note ? noteId : undefined}
        onClick={() => {
          if (window.getSelection()?.isCollapsed ?? true) openMark(m, false);
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            openMark(m, true);
          } else if (e.key === "Delete" || e.key === "Backspace") {
            // Like "Clear" in the computer-delivered exam: a clicked (focused) mark goes away with its note.
            e.preventDefault();
            if (!locked()) commit(clearRange(marks, target, m.start, m.end));
          }
        }}
        onMouseEnter={(e) => {
          if (m.note && !ui)
            setTip({ start: m.start, note: m.note, anchor: { left: e.clientX, top: e.clientY, bottom: e.clientY + 14 } });
        }}
        onMouseLeave={() => setTip(null)}
        onFocus={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          if (m.note && !ui) setTip({ start: m.start, note: m.note, anchor: { left: r.left, top: r.top, bottom: r.bottom } });
        }}
        onBlur={() => setTip(null)}
      >
        {text.slice(m.start, m.end)}
      </mark>,
    );
    last = m.end;
  }
  nodes.push(text.slice(last));

  const range = ui && ([ui.start, ui.end] as const);
  const here = range ? marksIn(marks, target, range[0], range[1]) : [];
  const anchor = () => (ui?.point ?? anchorOf(root.current, ui!.start, ui!.end));
  const hasNote = range ? noteFor(marks, target, range[0], range[1]) !== "" : false;

  return (
    <div className="mock-annotated">
      <div className="mock-copy" ref={root} tabIndex={-1} onContextMenu={onContextMenu}>
        {nodes}
      </div>
      {local.map(
        (m) =>
          m.note && (
            <span key={m.start} id={`${uid}-n${m.start}`} className="ann-sr">
              Ghi chú: {m.note}
            </span>
          ),
      )}
      {tip && !ui && <NoteTooltip id={`${uid}-tip`} note={tip.note} anchor={tip.anchor} />}
      {ui && range && ui.mode !== "note" && (
        <AnnotationBar
          anchor={anchor}
          layout={ui.mode === "menu" ? "menu" : "bar"}
          confirming={!!ui.confirming}
          notice={ui.notice}
          canHighlight={ui.from === "selection"}
          hasMarks={here.length > 0}
          hasBlockMarks={local.length > 0}
          hasNote={hasNote}
          focusFirst={!!ui.keyboard}
          onHighlight={() => commit(addHighlight(marks, target, range[0], range[1]))}
          onNote={() => setUi({ ...ui, mode: "note", confirming: false, notice: undefined })}
          onClear={() => commit(clearRange(marks, target, range[0], range[1]))}
          onAskClearAll={() => setUi({ ...ui, confirming: true })}
          onClearAll={() => commit(clearAll(marks, target))}
          onCancel={() => setUi({ ...ui, confirming: false })}
        />
      )}
      {ui && range && ui.mode === "note" && (
        <NoteEditor
          anchor={() => anchorOf(root.current, ui.start, ui.end) ?? ui.point ?? null}
          initial={noteFor(marks, target, range[0], range[1])}
          onDirty={setDirty}
          onSave={(value) => commit(setNote(marks, target, range[0], range[1], value))}
          onCancel={() => close(true)}
        />
      )}
    </div>
  );
}
