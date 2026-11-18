# CozySpeak v2 — Design contract

Single source of truth for the new UI in `web-v2/`. Every file in this folder follows it.
If code and this file disagree, fix the code (or update this file first, on purpose).

## 0. Hard rules

1. **Never modify anything in `../web/`.** The current UI keeps running at `http://127.0.0.1:3000`.
   `web-v2/` may only *import* from `../web/src` (read-only) through the `@legacy` alias.
2. v2 runs at **`http://127.0.0.1:3001`** (`npm run dev` inside `web-v2/`), proxying `/api` to `127.0.0.1:8000`
   exactly like v1. Same backend, no backend changes.
3. Feature screens (UC-01/02/03/06/07/09/10) are **reused from v1**, not rewritten. v2 owns only the shell:
   top nav, page context bar, home page, footer, theme.
4. New code never uses the old hex colours listed in §3. It uses the tokens in §2.
5. File names kebab-case, each file < 200 lines, TypeScript strict must pass (`npm run build`).
6. Keep Pippi (`@legacy/components/PippiMascot`) exactly as is — cute, pink, waving.

## 1. Look & feel

- Mood: **"strawberry milk · lavender · peach cream"** — unmistakably girly & cute at first glance, but calm:
  white/cream base, strawberry pink as the one primary, lavender + peach as secondary pastels. Pink is an accent,
  not the background. Rough ratio: 60% white/cream-white, 25% cream & pastel tints, 15% pink/lavender accents.
- Layout reference: tuhoc.dolenglish.vn mock-test page — horizontal top nav (logo left, items centre, one CTA right),
  breadcrumb row, a hero card with title + small facts, then a grid of cards each with one action button,
  multi-column footer. Generous whitespace, thin warm borders, soft shadows.
- Keep CozySpeak identity: 🎀 logo, Pippi, rounded shapes, small sparkles (🌸) used sparingly.
- **Names only** in navigation. No description sentences in tabs or cards (a short badge like "3 phần" is OK).
- Fonts: `Baloo 2` (has Vietnamese subset) **only via the `font-display` class in the v2 shell** (logo, hero,
  section titles, card names) — never applied globally, because it is too heavy for v1's Title-Case headings.
  Body `Be Vietnam Pro` (designed for Vietnamese diacritics), mono `JetBrains Mono`.
- Readability of reused v1 screens: `legacy-compat.css` (scoped to `.legacy-screen`) lifts 10/11/12px text to
  11.5/12.5/13px, caps extrabold at 700, bold-at-small-size at 600, narrows uppercase tracking.
- Radius: cards `rounded-2xl`, buttons & tabs `rounded-full`. Shadow: `0 2px 12px rgba(74,58,64,0.06)`.
- Content width: `max-w-6xl mx-auto px-4 sm:px-6`.

## 1b. Course-spec compliance (IELTS_Learning_Agent_cap_nhat_theo_phan_hoi_giang_vien.docx)

- **Rule 1.5.2:** every screen showing a band keeps the label "Điểm ước lượng do AI chấm, chỉ dùng để luyện tập,
  không thay thế điểm thi chính thức". The reused v1 screens already carry it — v2 must never hide/clip it
  (no CSS that hides v1 elements). v2 adds a site-wide footer note: "CozySpeak là dự án học tập, không phải sản phẩm
  chính thức của IELTS. Mọi band là điểm ước lượng do AI chấm, chỉ dùng để luyện tập."
- No IELTS logo or official-looking branding; "IELTS" only as a descriptive word ("Luyện thi IELTS").
- **Spec §5:** agent progress (trace panels) and results of every submitted UC stay visible — v2 reuses the v1 screens
  untouched, so UC-02/07 evidence highlighting, UC-07 per-examiner scores + moderator decision, UC-09 timer + submit
  confirmation, UC-10 teacher approval screen all remain. The shell must not remove access to any of them.
- No real learner data in v2 code or screenshots committed to the repo.

## 2. Tokens (Tailwind v4 `@theme`, defined in `src/styles/theme.css`)

| Token (class suffix) | Hex | Use |
|---|---|---|
| `page` | `#FFFCFA` | page background (cream-white) |
| `surface` | `#FFFFFF` | cards, nav |
| `cream-100` | `#FFF7F2` | soft panels, hero base, footer (peachy vanilla) |
| `cream-200` | `#FCEDE4` | hover on cream |
| `line` | `#F3E3E3` | default borders (blush-beige) |
| `blush-50/100/200/300` | `#FFF5F8` `#FDE6EE` `#FAD0DF` `#F5B3CB` | tints, chips, icon bubbles, accent borders |
| `blush-500` | `#E86A9A` | decorative only (sparkles, underline, dots) — never text |
| `blush-600` | `#C73C78` | **primary** strawberry: buttons (white text 4.83:1), links, active tab (4.53:1 on blush-50) |
| `blush-700` | `#A8305F` | hover of primary |
| `lavender-50/100/200/300` | `#F8F5FE` `#F1EBFC` `#E2D6F8` `#CDBAF0` | secondary pastel tints |
| `lavender-600` | `#7356B5` | lavender text/icons (4.99:1 on lavender-50; white on it 5.63:1) |
| `peach-50/100/200` | `#FFF7F1` `#FFEDE2` `#FFDCC7` | third pastel tints |
| `peach-700` | `#A04F2A` | peach text/icons (4.88:1 on peach-200) |
| `ink` | `#45303F` | main text, plum (12.0:1 on white) |
| `ink-soft` | `#75606F` | secondary text (5.74:1 white, 5.46:1 cream-100) |
| `butter` | `#FFEFD9` | highlight badge |

Use as `bg-page`, `text-ink`, `border-line`, `bg-blush-600`, `bg-lavender-100`, … Custom names avoid clashing
with Tailwind's built-in scales. Those built-in scales that v1 uses (`rose`, `pink`, `purple`, `indigo`, `blue`,
`emerald`, `amber`, `red`, `gray`) are **re-tuned in `theme.css` to the same pastel family** (rose→strawberry,
purple/indigo→lavender, blue→periwinkle, emerald→mint, amber→honey-peach, red→soft coral-red, gray→warm mauve-gray),
keeping success/warning/error distinguishable. New v2 code should still prefer the custom tokens.

## 3. Re-colouring the reused v1 screens (no edits to `../web`)

v1 hardcodes Tailwind arbitrary colours (`bg-[#FFF5F9]`, `hover:text-[#E04A86]`, `from-[#FFEBF3]`, `/40` opacity…).
A Vite plugin in `web-v2/vite-plugins/` rewrites these hex values **in the generated CSS only**
(case-insensitive, also `#RRGGBBAA` keeping the alpha byte). Map lives in `src/theme/legacy-palette-map.ts`:

| v1 | v2 | | v1 | v2 |
|---|---|---|---|---|
| `#5B2B3F` | `#45303F` | | `#FFF0F6` `#FFF0F5` `#FFF0F2` `#FDF2F8` | `#FFF5F8` |
| `#8B6275` | `#75606F` | | `#FFFDFE` | `#FFFFFF` |
| `#FFE0EC` | `#F3E3E3` | | `#FFB8D2` `#FFB8C6` | `#F5B3CB` |
| `#E04A86` `#FF6FA5` | `#C73C78` (one primary) | | `#FFCCD9` `#FFCCE1` | `#FAD0DF` |
| `#FFF9FC` | `#FFFCFA` | | `#C93874` | `#A8305F` |
| `#FFE6F0` | `#F8E8EA` | | `#B3264F` | `#8C2A50` |
| `#FFF5F9` | `#FFF7F2` | | `#FFD6E5` `#FFD6E7` | `#FBDCE7` |
| `#FFEBF3` `#FDE8EE` | `#FDE6EE` | | `#FFA6C0` | `#F1A8C2` |
| other arbitrary hexes (yellow flags etc.) | unchanged | | | |

SVG attributes inside TSX (Pippi) are not CSS, so they are untouched — intended.
v1 global classes used by reused screens must be re-declared in v2 CSS with v2 colours:
`.stationery-card`, `.stationery-card-soft`, `.highlighter-text`, `.highlighter-text-pink`, `.highlight-mode mark`,
plus scrollbar and `:focus-visible` styles.

## 4. Structure

```
web-v2/
  design.md                         this file
  README.md                         how to run v2
  package.json, vite.config.ts, tsconfig*.json, index.html, .gitignore
  vite-plugins/legacy-palette-remap-plugin.ts
  src/
    main.tsx
    app.tsx                         state + routing (ported from ../web/src/App.tsx, minus sidebar)
    theme/legacy-palette-map.ts
    styles/theme.css                @import tailwindcss, @source ../../web/src, @theme tokens, fonts
    styles/legacy-compat.css        §3 global classes
    navigation/nav-items.ts         one list: id, label, icon (lucide), badge — used by nav, home, footer, breadcrumb
    components/top-nav-bar.tsx
    components/sub-tab-strip.tsx    pills for the items of the active group (only if ≥ 2 items)
    components/page-context-bar.tsx breadcrumb + Speaking session controls
    components/home-page.tsx
    components/feature-card.tsx
    components/site-footer.tsx
```

Tooling notes: `resolve.dedupe` (or aliases) for `react`, `react-dom`, `lucide-react`, `clsx`, `tailwind-merge`
so legacy files never load a second React; TS `paths` for the same packages so types come from `web-v2`.
Dependencies pinned to the same versions as `../web/package.json`.

## 5. Navigation

Grouped by the learner's journey: **5 top-level items**, two of them groups with sub-tabs (names only).

| Group (top nav) | Group id | Items (id · label · lucide icon · badge for home cards) |
|---|---|---|
| Trang chủ | `home` | `home` · Trang chủ · `Home` |
| Kiểm tra trình độ | `placement` | `uc01-placement` · Kiểm tra trình độ · `Target` · 4 kỹ năng |
| Luyện tập | `practice` | `uc03-speaking` · Speaking · `Mic` · 3 phần — `uc02-writing` · Writing · `PenTool` · Task 1 & 2 — `uc06-srs` · Từ vựng · `BrainCircuit` · Flashcard |
| Thi thử | `exam` | `uc09-longtest` · Thi thử 4 kỹ năng · `Clock3` · Tạm dừng được |
| Đánh giá | `review` | `uc07-panel` · Hội đồng chấm · `Scale` · 2 giám khảo — `uc10-reports` · Báo cáo & duyệt điểm · `BarChart3` · Giáo viên |

Why this grouping (matches the course spec): learner journey = placement → practice → full mock → results;
UC-07 (panel + moderator) and UC-10 (teacher approval of escalated scores) form one "grading/review" area.

`nav-items.ts` exports the groups (with their items) plus helpers to find an item's group. A group with one item
navigates straight to it. Clicking a multi-item group opens its first item (Luyện tập → Speaking, Đánh giá → Hội đồng chấm).
All 7 implemented UC screens must stay reachable from the nav (spec §5: the app shows agent progress and results of every submitted UC).

**Top nav** (sticky, white, bottom border `line`, height 64px):
- Left: 🎀 badge (blush-100 circle) + "CozySpeak" (Baloo 2) → home.
- Centre (≥ lg; at md the row is too tight once logo + 5 tabs + CTA/exam controls share 720px): the 5 group tabs, `rounded-full px-4 py-2 text-sm font-semibold`. Inactive `text-ink-soft hover:text-ink hover:bg-cream-100`;
  active group `bg-blush-50 text-blush-600` + 2px blush-500 underline. `aria-current="page"` on the active group.
- Right: CTA pill "Luyện Speaking" (`bg-blush-600 text-white hover:bg-blush-700`) → `uc03-speaking`. Hidden < sm.
- < lg: second row under the logo row with the 5 group tabs, horizontally scrollable if needed (no scrollbar,
  active tab scrolled into view). No drawer, no hamburger, no hover dropdowns (touch-friendly).

**Sub-tab strip** (only when the active group has ≥ 2 items; sits directly under the nav, on `surface`, like a chip row):
pills with icon + name, active pill `bg-blush-600 text-white`, inactive `bg-cream-100 text-ink hover:bg-cream-200`.
Scrollable horizontally on small screens. `aria-current="page"` on the active pill.

**Sticky height rule:** only the 64px nav row is sticky (≤ 80px total at ≥ lg) because v1 `ExamSidebar` sticks at
`lg:top-20` (80px); anything taller hides the exam timer. The sub-tab strip and breadcrumb scroll with the page.

**Page context bar** (not on home): breadcrumb `Trang chủ › {group} › {item}` (the group part is skipped for
single-item groups) on a cream-100 strip.

**Speaking exam controls** (only while a Speaking session is in the exam screen): shown in the right slot of the
sticky nav row instead of the CTA, so they stay reachable while scrolling like v1 `HeaderBar`: session code + copy,
"Tải lại", "Thoát" (no mode label — the exam room shows it, and it overflowed the row at 1280px) — disabled while busy; refresh errors visible at every width (`role="alert"`).

## 6. Home page (dol-inspired)

1. **Hero card** (`bg-cream-100`, `rounded-3xl`, soft blush blobs): chip "🌸 Luyện thi IELTS"; H1 "Chào bạn, mình là **Pippi**!";
   one short line "Cùng luyện IELTS mỗi ngày nhé."; buttons: primary "Thi thử Speaking", secondary (white, border `line`)
   "Kiểm tra trình độ". Right: `PippiMascot mood="waving" size=200` (the SVG art only fills ~60% of its box) with
   speech bubble "Hi! 🌸". Facts row: "7 chức năng · 4 kỹ năng".
2. **Feature sections** (order = learner journey): "Bắt đầu" (Kiểm tra trình độ + Thi thử 4 kỹ năng — the two
   single-item groups side by side), "Luyện tập" (Speaking, Writing, Từ vựng), "Đánh giá" (Hội đồng chấm,
   Báo cáo & duyệt điểm). Each: small section title, then a grid (1 / 2 / 3 columns by breakpoint) of
   `feature-card` = icon in blush-100 circle, name, badge chip, "Vào học →" text button. Whole card clickable,
   hover lifts 2px + border blush-200. No descriptions.
3. Footer (all pages): cream-100, columns "CozySpeak" (logo + "Nhóm 38 · SE373"), "Luyện tập", "Thi & kiểm tra"
   (Kiểm tra trình độ, Thi thử 4 kỹ năng), "Đánh giá"; below the columns the §1b disclaimer line. Small text ink-soft.

### 6b. Girly-cute details (shell only, keep them light)

- **Group tones** — each nav group has a pastel tone used for its icon bubbles, home section title marker and
  sub-tab accents: Bắt đầu/Kiểm tra trình độ & Thi thử = peach, Luyện tập = strawberry (blush), Đánh giá = lavender.
  Icon bubble: `bg-{tone}-100 text-{tone}-600/700`. Primary buttons stay strawberry everywhere.
- **Hero**: soft diagonal gradient `from-blush-50 via-cream-100 to-lavender-50`, a faint polka-dot overlay
  (radial-gradient dots, blush-200, ~8% opacity, 18px grid), two or three tiny ✦ / ♡ sparkles (blush-500 /
  lavender-300, aria-hidden, gentle `motion-safe` twinkle). Pippi + "Hi! 🌸" bubble unchanged.
- **Section titles** on home: small tone-coloured ✦ before the text; a short wavy or rounded underline is fine.
- **Cards**: white, `rounded-3xl`, border `line`; hover → border `blush-200` + soft pink glow
  `shadow-[0_8px_24px_rgba(199,60,120,0.10)]` + lift 2px (motion-safe). Badge chips use the group tint.
- **Nav**: active group pill `bg-blush-50 text-blush-600` with a 3px rounded blush-500 underline; logo 🎀 bubble
  `bg-blush-100` with a tiny ♡. CTA pill strawberry with a subtle top-light gradient (`from-blush-500 to-blush-600`
  is NOT allowed for text contrast — keep solid `bg-blush-600`, add `shadow-[0_4px_14px_rgba(199,60,120,0.25)]`).
- **Footer**: cream-100 with a thin scalloped or dotted top edge in blush-200; "Made with ♡ by Nhóm 38".
- Don't: full-pink backgrounds, neon/saturated pinks, more than 3 sparkles per view, glitter animations,
  decorative text in low contrast.

## 6c. Từ vựng (UC-06) — v2's own screen, layout cloned from study4's flashcard pages

The only feature screen v2 rebuilds instead of reusing (v1 `VocabScreen` stays untouched in `../web`). Same API
(`api.srs*` from `@legacy/services/api-client`), same types (`SrsCard`, `SrsNext`, `SrsReviewResult`…), no backend change.
Reuse v1 `SrsTracePanel` (agent progress, spec §5), `SrsTopicPicker` (add-by-topic) and `TTSService` (🔊) via `@legacy`.

**Spec boundary (UC-06):** the SM-2 schedule may only change through the agent-graded exercise
(`srsNext` → learner answer → `srsReview`). Flashcards are a self-study view: **no API writes**, ratings are local only.
Card data has word, meaning, collocations, example, SM-2 fields — **no phonetic, part of speech or image**, so those
study4 elements are omitted (never invented).

Inside the screen, three pill tabs (names only): **Flashcards** · **Bài tập** · **Thêm từ**, plus a small stats row
(Đến hạn · Tổng thẻ · Thẻ mới · Đã thuộc) from `srsStats`. Width `max-w-4xl`.

**Flashcards › list** (study4 list page): H1 "Flashcards: Từ vựng của tôi"; full-width outlined button
"Luyện tập flashcards" (blush-50 bg, blush-200 border, blush-600 text); under it a "🔀 Xem ngẫu nhiên" link (starts
practice with shuffled order); "Danh sách có N từ"; then one white `rounded-3xl` card per word: **word** + round 🔊
button (TTS), "Định nghĩa:" meaning, "Ví dụ:" bullet example, collocation chips (lavender tint), small meta
"Ôn tiếp {due_date}", and a quiet "Xoá" text button (confirm, `srsDeleteCard`, refresh). Empty state → link to Thêm từ.

**Flashcards › practice** (study4 review page):
- Notice banner (butter/peach tint, rounded): "Luyện nhanh bằng flashcards — không thay đổi lịch ôn. Muốn agent
  chấm và xếp lịch SM-2, hãy làm phần Bài tập."
- Progress line "Thẻ {i}/{n}" + thin blush progress bar; "Thoát" back to list.
- Big flip card (min-h ~360px, white, `rounded-3xl`, border `line`, soft shadow): "Từ mới" outline pill top-right
  (peach) when the card is new (`repetitions === 0 && last_reviewed === null` — same rule as the server's "Thẻ mới" stat; SM-2 also resets repetitions after a lapse); **front** = word large centred + 🔊; **back** = left-aligned "Định nghĩa:" /
  "Ví dụ:" / collocations. Flip icon (lucide `Repeat2`) bottom-right; click card / Space / Enter flips. 3D flip
  animation under `motion-safe`, instant swap otherwise; back face must be readable by screen readers only when shown.
- Rating panel below (white card, 4 equal columns, icon over label): **Dễ** (Smile, emerald-700) · **Trung bình**
  (Meh, amber-700) · **Khó** (Frown, red-700) · **Đã biết, bỏ qua** (ChevronsRight, ink-soft). Keys 1–4.
  Local queue only: Dễ / Đã biết → card leaves this round; Trung bình → re-queued ~4 cards later; Khó → ~2 later.
- End: "🎉 Xong lượt luyện" + counts per rating + buttons "Luyện lại" and "Làm bài tập" (switches tab).

**Bài tập** (agent-graded SM-2 exercise — an exercise, not a flashcard):
- Header "Bài tập ôn từ" + "Còn {remaining} câu đến hạn"; notice line "Agent chấm câu trả lời, lịch ôn do SM-2 tính
  trên máy chủ".
- Exercise card: kind chip ("Điền từ còn thiếu" for `fill`, "Đặt câu với từ" for `use`); prompt large; hint +
  instruction; input (single line for `fill`, 3-row textarea for `use`; both `maxLength` 500 = backend limit); "Kiểm tra" primary; Enter submits
  (Ctrl/⌘+Enter for textarea). Busy → "Agent đang chấm…".
- Result block in the same card: verdict chip with face icon — correct → Smile "Chính xác" (emerald),
  minor_typo → Meh "Gần đúng" (amber), wrong → Frown "Chưa đúng" (red); feedback; "Ví dụ:" example;
  "Ôn lại «word» vào {due_date} (sau {interval} ngày)"; button "Câu tiếp theo ({remaining})" / "Hoàn thành".
- `SrsTracePanel` for the last run (success or failed run id) under the card. Errors shown inline.
- Done state: "🎉 Hôm nay bạn đã ôn xong!" + link to Flashcards / Thêm từ.

**Thêm từ:** same behaviour as v1 AddTab (manual word form with optional "câu bạn đã viết" context and
"Tự nhập nghĩa và câu ví dụ" toggle → `srsAddCard`; or `SrsTopicPicker`), restyled with v2 tokens; show the created
card as a mini word card + `SrsTracePanel`. Lock tab switching while topic creation is busy (as v1).

## 7. Behaviour to preserve from v1 `App.tsx`

Speaking session flow (open / restore active session from localStorage / stale-response guard via `activeIdRef` /
busy lock / unsent-draft confirm on leave / results screen / new practice). Copy the logic, don't import v1 `App`.
Switching tabs scrolls to top. Unknown states fall back to home.

## 8. Accessibility

Contrast ≥ 4.5:1 for body text (tokens above are checked). Visible focus ring `blush-600`. Nav is a `<nav aria-label>`
with buttons. Respect `prefers-reduced-motion` for hover/bounce animations (spinners keep spinning — they are the
only busy signal). Works at 360px width without horizontal page scroll.
Known exception (v1, not fixable without editing `../web`): UC-10 `UC10TeacherReports` overflows ~31px at 360px
because of its own button row.

## 9. Done when

- `cd web-v2 && npm install && npm run build` passes.
- `git status ../web` shows no changes made by v2 work.
- Built CSS contains none of the v1 hexes from §3 in declaration values (case-insensitive grep for old hexes
  not preceded by `\`; escaped class selectors like `.bg-\[\#FFF5F9\]` legitimately keep the old hex), **and no bare
  `oklab(`/`lab(`/`oklch(` colour values** (they would mean a colour got converted before the remap could see it;
  Tailwind's own optimizer is therefore disabled in `vite.config.ts`).
- Every nav tab opens its v1 screen at :3001; Speaking session flow works against the backend.
- Screenshots at 1280px and 390px look like §1 (reviewed by eye).
