import html
import json
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st
import streamlit.components.v1 as components

from agent.bank import session_item
from agent.config import DISCLAIMER, ROOT, Settings
from agent.graph import AgentError
from agent.provider import ModelError, UITModel
from agent.service import SpeakingService
from agent.storage import Store
from agent.tools import load_bank

st.set_page_config(page_title="Speaking Practice · CozySpeak", page_icon="🎀", layout="wide")


def load_css():
    css = (Path(__file__).parent / "style.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


load_css()


def event_label(event):
    labels = {
        "run_started": "Bắt đầu xử lý", "node_started": "Bước: " + event.get("node", ""),
        "model_started": "Đang gọi Gemma UIT", "model_completed": "Đã nhận phản hồi model",
        "tool_started": "Gọi tool: " + event.get("tool", ""),
        "tool_completed": "Tool hoàn tất: " + event.get("tool", ""),
        "skill_loaded": "Đã đọc skill speaking-examiner", "schema_repair": "Đang sửa đầu ra theo schema",
        "final_validated": "Đã kiểm tra kết quả", "run_completed": "Đã lưu phiên",
        "guardrail": "Đã áp dụng quy tắc của phiên thi",
        "adaptive_question_plan": "Đang chọn cách hỏi tiếp theo từ nội dung bạn đã trả lời",
        "semantic_question_review": "Đã kiểm tra câu hỏi có lặp ý trước đó không",
    }
    return labels.get(event["event"], event["event"])


def service():
    return SpeakingService(UITModel(Settings.load()))


def render_result(session):
    result = session.assessment
    st.markdown(
        f'<div class="result-banner"><span class="eyebrow">PHIÊN LUYỆN TẬP ĐÃ HOÀN THÀNH</span>'
        f'<h2>Rất tốt, bạn đã hoàn thành {len(session.answers)} lượt trả lời.</h2>'
        f'<p>{session_item(session)["topic"]} · Thời gian {format_duration(session.elapsed_seconds)}</p></div>',
        unsafe_allow_html=True,
    )
    st.subheader("Nhận xét cho phiên luyện tập")
    st.warning(result["disclaimer"])
    if result.get("bank_provenance", {}).get("verification") == "pending_human_review":
        st.info("Phiên này dùng bộ đề nháp đang chờ nhóm rà soát.")
    st.metric("Band tổng ước lượng từ 3 tiêu chí text", result["overall_band"])
    st.caption(result["limitations"] + " Độ tin cậy: " + result["confidence"] + ".")
    labels = {
        "fluency_coherence": "Fluency & Coherence · quan sát từ text",
        "lexical_resource": "Lexical Resource",
        "grammatical_range_accuracy": "Grammatical Range & Accuracy",
        "pronunciation": "Pronunciation",
    }
    for criterion in result["criteria"]:
        band = criterion["band"]
        title = labels[criterion["criterion"]] + (
            f" · Ước lượng {band}" if band is not None else " · not_assessed"
        )
        with st.expander(title, expanded=True):
            st.write(criterion["comment"])
            for evidence in criterion["evidence"]:
                st.caption(
                    f"Câu trả lời {evidence['turn_id']} · "
                    f"vị trí {evidence['start_char']}–{evidence['end_char']} trong transcript"
                )
                st.text(evidence["quote"])
            if criterion["descriptor_refs"]:
                st.caption("Speaking descriptor refs: " + ", ".join(criterion["descriptor_refs"]))
    st.markdown("**Gợi ý luyện tập tiếp theo**")
    for improvement in result["improvements"]:
        st.write("• " + improvement)
    st.link_button(
        "Xem Speaking band descriptors chính thức",
        "https://ielts.org/cdn/ielts-guides/ielts-speaking-band-descriptors.pdf",
    )
    st.subheader("Hội thoại trong phòng thi")
    for answer in session.answers:
        with st.chat_message("assistant", avatar="🎀"):
            st.caption(f"Giám khảo · Part {answer.part}")
            st.write(answer.question)
        with st.chat_message("user", avatar="🗣️"):
            st.write(answer.text)
    transcript = "\n\n".join(
        f"Examiner (Part {answer.part}): {answer.question}\nCandidate: {answer.text}"
        for answer in session.answers
    )
    st.download_button(
        "📥 Tải transcript (.txt)", transcript,
        file_name="cozyspeak-transcript.txt", mime="text/plain",
    )
    with st.expander("Transcript dùng đối chiếu dẫn chứng"):
        st.text(result["transcript"])
    st.download_button(
        "Tải kết quả JSON", json.dumps(result, ensure_ascii=False, indent=2),
        file_name="speaking-practice-result.json", mime="application/json",
    )


def format_duration(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def session_code(session_id):
    return "SP-" + session_id[:4].upper()


def render_speech_button(text, key):
    safe_text = json.dumps(text, ensure_ascii=False)
    components.html(
        f"""<button id="speak-{key}" style="border:1px solid #ffc7d9;border-radius:8px;
        padding:8px 12px;background:#fff5f9;color:#a93666;font-weight:700;cursor:pointer">
        🔊 Nghe câu hỏi</button><script>
        const button = document.getElementById('speak-{key}');
        button.onclick = () => {{
          if (!window.speechSynthesis) {{ button.textContent = 'TTS không khả dụng'; return; }}
          if (window.speechSynthesis.speaking) {{ window.speechSynthesis.cancel();
            button.textContent = '🔊 Nghe câu hỏi'; return; }}
          const utterance = new SpeechSynthesisUtterance({safe_text});
          utterance.lang = 'en-US';
          utterance.onstart = () => button.textContent = 'Đang đọc... (Dừng)';
          utterance.onend = () => button.textContent = '🔊 Nghe câu hỏi';
          window.speechSynthesis.speak(utterance);
        }};
        </script>""",
        height=48,
    )


def render_session_controls(session, store):
    st.markdown("#### Phiên hiện tại")
    st.code(session_code(session.session_id), language=None)
    if st.button("💾 Lưu phiên ngay", key="save_session", use_container_width=True):
        store.save_attempt(session)
        st.session_state.last_saved_at = datetime.now().strftime("%H:%M:%S")
        st.toast("Đã lưu phiên vào bộ nhớ local.")
    st.caption(
        "Đã lưu " + st.session_state.get("last_saved_at", "tự động sau mỗi lượt trả lời")
    )
    st.download_button(
        "⬇ Xuất phiên (.json)", session.model_dump_json(indent=2),
        file_name=f"{session_code(session.session_id).lower()}.json",
        mime="application/json", use_container_width=True,
    )
    if st.button("Thoát về trang chủ", key="exit_session", use_container_width=True):
        store.save_attempt(session)
        del st.session_state.session_id
        st.rerun()


def render_exam(session, store):
    item = session_item(session)
    total = len(item["part1"]) + 1 + 4
    answered_by_part = {part: sum(answer.part == part for answer in session.answers)
                        for part in (1, 2, 3)}
    elapsed = max(session.elapsed_seconds, time.time() - session.created_at)
    session.elapsed_seconds = elapsed
    left, right = st.columns([1.8, 1], gap="large")
    with left:
        st.progress(
            min(len(session.answers) / total, 1),
            text=f"Tiến độ · {len(session.answers)}/{total} lượt trả lời",
        )
        part_label = {
            "part1": "Part 1 · Giới thiệu & làm quen",
            "part2_prepare": "Part 2 · Chuẩn bị cue card",
            "part2": "Part 2 · Long turn",
            "part3": "Part 3 · Thảo luận mở rộng",
            "assessment": "Đang chờ nhận xét",
        }[session.part]
        st.subheader(part_label)
        st.markdown('<div class="examiner-note">🎀 Hi, I’m Pippi, your examiner. Take your time and answer naturally.</div>',
                    unsafe_allow_html=True)
        st.toggle("Highlight nội dung", value=True, key="highlight_question")
        if session.part == "part2_prepare":
            cue = item["cue_card"]
            st.markdown('<div class="cue-card"><span>🎀 CUE CARD</span>', unsafe_allow_html=True)
            st.markdown(f'**{html.escape(cue["prompt"])}**')
            st.caption("You should say:")
            for bullet in cue["bullets"]:
                st.markdown(f"- {html.escape(bullet)}")
            st.markdown("</div>", unsafe_allow_html=True)
            preparation(session.session_id, session.preparation_started_at)
        elif session.part in {"part1", "part2", "part3"}:
            question = session.current_question
            render_speech_button(question, session.part)
            visible = st.toggle("Hiện transcript câu hỏi", value=False, key="show_question")
            if visible:
                if st.session_state.get("highlight_question", True):
                    st.markdown(
                        f'<div class="question-text"><mark class="hl">{html.escape(question)}</mark></div>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown(f'<div class="question-text">{html.escape(question)}</div>',
                                unsafe_allow_html=True)
            if session.pending_action:
                st.warning("Câu trả lời đã được lưu. Agent cần hoàn tất bước tiếp theo.")
                if st.button("Thử lại bước agent", type="primary"):
                    try:
                        with st.status("Agent đang tiếp tục…", expanded=True) as status:
                            service().retry(session.session_id, lambda e: status.write(event_label(e)))
                        st.rerun()
                    except (ModelError, AgentError, ValueError) as error:
                        st.error(str(error))
            else:
                answer_key = f"answer_{session.session_id}_{len(session.answers)}"
                answer_text = st.text_area(
                    "Câu trả lời bằng tiếng Anh", height=220 if session.part == "part2" else 150,
                    max_chars=6000, key=answer_key,
                )
                word_count = len(answer_text.split())
                st.caption(f"{word_count} từ" + (" · Hãy viết dài hơn một chút nhé." if word_count < 3 else ""))
                if st.button("Gửi câu trả lời", type="primary", key=f"submit_{answer_key}"):
                    try:
                        with st.status("Đang lưu bài và xử lý…", expanded=True) as status:
                            service().answer(
                                session.session_id, answer_text,
                                lambda event: status.write(event_label(event)),
                            )
                            status.update(label="Đã hoàn tất bước này", state="complete")
                        st.session_state.last_saved_at = datetime.now().strftime("%H:%M:%S")
                        del st.session_state[answer_key]
                        st.rerun()
                    except (ModelError, AgentError, ValueError) as error:
                        st.error(str(error))
        elif session.part == "assessment":
            st.info("Phiên đang chờ agent hoàn tất nhận xét.")

    with right:
        st.markdown('<div class="control-panel">', unsafe_allow_html=True)
        st.markdown("#### Thời gian làm bài")
        st.metric("Tổng thời gian", format_duration(elapsed))
        st.caption(f"Part 1: {answered_by_part[1]} lượt · Part 2: {answered_by_part[2]} lượt · Part 3: {answered_by_part[3]} lượt")
        st.divider()
        render_session_controls(session, store)
        st.divider()
        st.markdown("#### Bảng câu hỏi")
        for part, title in ((1, "Part 1"), (2, "Part 2"), (3, "Part 3")):
            count = len(item["part1"]) if part == 1 else 1 if part == 2 else 4
            st.caption(title)
            cols = st.columns(min(count, 5))
            for index in range(count):
                done = index < answered_by_part[part]
                label = "✓" if done else str(index + 1)
                cols[index].markdown(
                    f'<div class="palette-item {"done" if done else ""}">{label}</div>',
                    unsafe_allow_html=True,
                )
        st.caption("Câu hỏi được phát tuần tự; Part 3 có câu đào sâu theo câu trả lời.")
        st.markdown("</div>", unsafe_allow_html=True)


def render_trace(session):
    rows = []
    for run_id in session.run_ids:
        path = ROOT / "runtime" / "traces" / f"{run_id}.jsonl"
        if path.exists():
            rows.extend(json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())
    st.caption("Trace chỉ có metadata; không ghi nội dung câu trả lời hay prompt model.")
    st.json(rows, expanded=False)


def preparation(session_id, started_at):
    deadline_ms = int((started_at + 60) * 1000)
    components.html(
        f"""<div style="font:16px sans-serif;color:#5B2B3F;padding:10px 0">
        Thời gian chuẩn bị còn lại<br><strong id="clock" style="font-size:32px;color:#E04A86"></strong>
        <div id="ready" style="margin-top:8px"></div></div>
        <script>
        function tick() {{
            const remaining = Math.max(0, Math.ceil(({deadline_ms} - Date.now()) / 1000));
            document.getElementById('clock').textContent = remaining + ' giây';
            document.getElementById('ready').textContent = remaining === 0
                ? 'Bạn đã có đủ thời gian chuẩn bị. Hãy bắt đầu trả lời.' : '';
        }}
        tick(); setInterval(tick, 250);
        </script>""",
        height=115,
    )
    st.caption("Chuẩn bị ý chính. Khi đủ 1 phút, bắt đầu phần trả lời dài bằng text.")
    if st.button("Bắt đầu trả lời Part 2", type="primary"):
        try:
            service().begin_part2(session_id)
            st.rerun()
        except ValueError as error:
            st.info(str(error))


store = Store()

if "session_id" not in st.session_state:
    st.markdown("""
    <div class="hero home-hero">
      <div class="hero-copy">
        <span class="pill">IELTS SPEAKING · MOCK TEST</span>
        <h1>Chào mừng đến với <span>CozySpeak</span></h1>
        <p>Phòng luyện tập nhẹ nhàng để bạn nghe câu hỏi, sắp xếp ý và trả lời trọn vẹn từng phần.</p>
      </div>
      <svg class="pippi" viewBox="0 0 160 160" role="img" aria-label="Pippi, giám khảo CozySpeak">
        <circle cx="80" cy="86" r="58" fill="#FFE0EC"/>
        <path d="M39 62 29 24l34 19M121 62l10-38-34 19" fill="#FFFDFE" stroke="#E04A86" stroke-width="5" stroke-linejoin="round"/>
        <ellipse cx="80" cy="85" rx="42" ry="45" fill="#FFFDFE" stroke="#E04A86" stroke-width="4"/>
        <path d="M63 82h2m30 0h2" stroke="#5B2B3F" stroke-width="7" stroke-linecap="round"/>
        <path d="M74 98q6 8 12 0" fill="none" stroke="#E04A86" stroke-width="4" stroke-linecap="round"/>
        <circle cx="59" cy="94" r="7" fill="#FFB8D2"/><circle cx="101" cy="94" r="7" fill="#FFB8D2"/>
        <path d="m112 34 8-11 8 11 12 2-9 8 2 12-13-6-12 6 2-12-9-8z" fill="#FF6FA5"/>
      </svg>
    </div>
    """, unsafe_allow_html=True)

    saved_sessions = store.list_sessions()
    unfinished = [(saved, updated) for saved, updated in saved_sessions if saved.part != "completed"]
    if unfinished:
        active, updated_at = unfinished[0]
        total = len(session_item(active)["part1"]) + 1 + 4
        st.markdown("#### Tiếp tục phiên gần nhất")
        with st.container(border=True):
            card_left, card_right = st.columns([3, 1])
            with card_left:
                st.markdown(f"### {session_code(active.session_id)} · {session_item(active)['topic']}")
                st.caption(
                    f"Full Test · {len(active.answers)}/{total} lượt · {active.part} · "
                    f"{format_duration(max(active.elapsed_seconds, time.time() - active.created_at))} · "
                    f"Lưu lúc {datetime.fromtimestamp(updated_at).strftime('%H:%M:%S')}"
                )
                st.progress(min(len(active.answers) / total, 1))
            with card_right:
                if st.button("▶ Tiếp tục", type="primary", use_container_width=True):
                    st.session_state.session_id = active.session_id
                    st.rerun()
                st.download_button(
                    "Tải về (.json)", active.model_dump_json(indent=2),
                    file_name=f"{session_code(active.session_id).lower()}.json",
                    mime="application/json", use_container_width=True,
                )
                if st.button("Xóa phiên", key="delete_active", use_container_width=True):
                    store.delete(active.session_id)
                    st.rerun()

    with st.expander(f"Khôi phục và lịch sử phiên ({len(saved_sessions)})"):
        restore_col, import_col = st.columns(2)
        with restore_col:
            resume_id = st.text_input("Mã phiên", placeholder="SP-A1B2")
            if st.button("Mở phiên", use_container_width=True):
                try:
                    normalized_id = resume_id.strip().removeprefix("SP-").removeprefix("sp-").lower()
                    session = store.get(normalized_id)
                    st.session_state.session_id = session.session_id
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
        with import_col:
            uploaded = st.file_uploader("Nhập từ tệp .json", type="json")
            if uploaded and st.button("Nhập phiên", use_container_width=True):
                try:
                    from agent.models import Session

                    imported = Session.model_validate_json(uploaded.getvalue())
                    store.save_attempt(imported)
                    st.session_state.session_id = imported.session_id
                    st.rerun()
                except ValueError as error:
                    st.error(f"Tệp phiên không hợp lệ: {error}")
        for saved, updated_at in saved_sessions:
            row_left, row_right = st.columns([4, 1])
            with row_left:
                st.write(
                    f"**{session_code(saved.session_id)}** · {session_item(saved)['topic']} · "
                    f"{saved.part} · {len(saved.answers)} lượt · "
                    f"{datetime.fromtimestamp(updated_at).strftime('%d/%m %H:%M')}"
                )
            with row_right:
                if st.button("Mở", key=f"resume_{saved.session_id}"):
                    st.session_state.session_id = saved.session_id
                    st.rerun()

    st.markdown("#### Chọn chủ đề cho Full Test")
    try:
        items = load_bank()
    except ValueError as error:
        st.error(str(error))
        st.stop()
    item_id = st.selectbox(
        "Chủ đề", [item["item_id"] for item in items],
        format_func=lambda selected: next(item["topic"] for item in items if item["item_id"] == selected),
        label_visibility="collapsed",
    )
    selected_item = next(item for item in items if item["item_id"] == item_id)
    mode_col, details_col = st.columns([3, 2], gap="large")
    with mode_col:
        with st.container(border=True):
            st.markdown("### 🌸 Full Test")
            st.write("Một lượt thi liền mạch qua Part 1, cue card Part 2 và thảo luận Part 3.")
            st.caption(
                f"{len(selected_item['part1'])} câu Part 1 · 1 cue card · 4 câu Part 3 · "
                "Thời gian gợi ý 11–14 phút"
            )
            if selected_item.get("verification", {}).get("status") == "pending_human_review":
                st.info("Bộ đề nháp do AI biên soạn, đang chờ nhóm rà soát.")
            if not (ROOT / "runtime/knowledge/descriptors.json").exists():
                st.error("Chưa cài Speaking descriptors. Chạy bước setup trong README trước khi bắt đầu.")
            elif st.button("🎤 Bắt đầu làm bài", type="primary", use_container_width=True):
                try:
                    session = service().start(item_id)
                    st.session_state.session_id = session.session_id
                    st.rerun()
                except ValueError as error:
                    st.error(str(error))
    with details_col:
        st.markdown("### Phiên thi gồm")
        st.write("**01 · Làm quen**  Câu hỏi ngắn về cuộc sống hằng ngày.")
        st.write("**02 · Long turn**  Cue card và 1 phút chuẩn bị.")
        st.write("**03 · Thảo luận**  Câu hỏi mở rộng theo câu trả lời.")
        st.write("**04 · Nhận xét**  Ba tiêu chí từ text, dẫn chứng và gợi ý luyện tập.")
    st.stop()

try:
    session = store.get(st.session_state.session_id)
except ValueError:
    del st.session_state.session_id
    st.rerun()

if session_item(session).get("verification", {}).get("status") == "pending_human_review":
    st.caption("Bộ đề nháp đang dùng thử · chưa được nhóm xác nhận chất lượng.")

header_left, header_right = st.columns([4, 1])
with header_left:
    st.markdown(
        f'<div class="session-header"><span class="brand-mark">🎀 Speaking Practice</span>'
        f'<span class="session-title">Full Test · Part 1 - 2 - 3</span>'
        f'<span class="session-badge">{session_code(session.session_id)}</span></div>',
        unsafe_allow_html=True,
    )
with header_right:
    components.html(
        f"""<button style="width:100%;padding:9px;border:1px solid #ffc7d9;border-radius:8px;
        background:#fff;color:#a93666;font-weight:700;cursor:pointer" onclick="navigator.clipboard
        .writeText('{session_code(session.session_id)}')">⧉ Sao chép mã</button>""",
        height=42,
    )

practice, history, trace_tab = st.tabs(["Luyện tập", "Các câu đã trả lời", "Tiến trình agent"])
with history:
    for answer in session.answers:
        st.markdown(f"**Part {answer.part} · Câu {answer.turn_id}**")
        st.text(answer.question)
        st.text(answer.text)
        st.divider()
    if not session.answers:
        st.caption("Câu trả lời sẽ xuất hiện tại đây và được lưu sau mỗi lần nộp.")
with trace_tab:
    render_trace(session)
with practice:
    if session.part == "completed":
        render_result(session)
    else:
        if "future_question_request_blocked" in session.flags:
            st.info("Trong phiên thi, câu hỏi Part 3 chỉ được hiển thị khi đến lượt. Hãy trả lời câu hiện tại.")
        render_exam(session, store)

st.caption(DISCLAIMER)
