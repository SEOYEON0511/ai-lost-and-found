import os
import html
import re

import gradio as gr

# 2~5단계 모듈 임포트
from matcher import search_top5_items
from image_analyzer import analyze_lost_item_image
from speech_helper import speech_to_text, parse_speech_to_query, text_to_speech
from doc_analyzer import analyze_lost_report_document

CSV_PATH = "data/found_items_detail.csv"
NO_IMG_URL = "https://minwon24.police.go.kr/images/sub/img02_no_img.gif"


# =====================================
# 유틸 (HTML 이스케이프 / 빈 값 처리)
# =====================================
def esc(value) -> str:
    """CSV·AI 결과값을 HTML에 안전하게 넣기 위한 이스케이프"""
    return html.escape(str(value), quote=True)


def clean(value, default="-") -> str:
    """NaN / 빈 값 / 'nan' 문자열을 기본값으로 치환"""
    text = str(value).strip() if value is not None else ""
    if not text or text.lower() == "nan":
        return default
    return text


# =====================================
# 커스텀 CSS  —  컨셉: "유실물 보관표(Tag) + 접수증"
# 종이 질감 배경 / 굵은 잉크 테두리 / 하드 섀도 / 주황 태그 포인트
# =====================================
CUSTOM_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Black+Han+Sans&family=Noto+Sans+KR:wght@400;500;700;800&family=Space+Mono:wght@400;700&display=swap');

:root {
    --paper: #f3ecde;
    --card: #fffaf0;
    --ink: #17233b;
    --orange: #ff5a1f;
    --yellow: #ffc933;
    --muted: #6b7280;
}

/* ---------- 전체 배경: 종이 + 도트 ---------- */
html, body, gradio-app, .gradio-container, .main, .app {
    background-color: var(--paper) !important;
    background-image: radial-gradient(#d8ccb2 1.1px, transparent 1.1px) !important;
    background-size: 20px 20px !important;
}

html, body {
    min-height: 100vh !important;
    margin: 0 !important;
}

body, .gradio-container {
    font-family: 'Noto Sans KR', -apple-system, system-ui, sans-serif !important;
    color: var(--ink) !important;
    word-break: keep-all;
    overflow-wrap: anywhere;
}

.gradio-container {
    max-width: 1240px !important;
    margin: 0 auto !important;
    padding: 24px !important;
}

footer { display: none !important; }

/* ---------- 상단 바 ---------- */
.site-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 6px 4px 0;
}

.brand { display: flex; align-items: center; gap: 12px; }

.brand-mark {
    width: 44px; height: 44px;
    background: var(--orange);
    border: 2.5px solid var(--ink);
    border-radius: 12px;
    box-shadow: 3px 3px 0 var(--ink);
    display: flex; align-items: center; justify-content: center;
    transform: rotate(-6deg);
}

.brand-name {
    font-family: 'Black Han Sans', sans-serif;
    font-size: 26px;
    letter-spacing: -0.5px;
    color: var(--ink);
    line-height: 1;
}

.brand-name .brand-ai {
    background: var(--yellow);
    border: 2px solid var(--ink);
    border-radius: 8px;
    padding: 1px 7px 2px;
    margin-right: 6px;
    font-size: 20px;
    vertical-align: 2px;
}

.brand-tag {
    font-family: 'Space Mono', monospace;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 1.5px;
    color: var(--ink);
    border: 2px solid var(--ink);
    border-radius: 999px;
    padding: 5px 14px;
    background: var(--card);
}

/* ---------- 히어로 ---------- */
.hero {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
    padding: 36px 8px 22px;
}

.hero-eyebrow {
    font-family: 'Space Mono', monospace;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 3px;
    color: var(--orange);
    margin-bottom: 14px;
}

.hero-headline {
    font-family: 'Black Han Sans', sans-serif;
    font-size: clamp(46px, 7.5vw, 88px);
    line-height: 1.08;
    letter-spacing: -2px;
    color: var(--ink);
    margin: 0 0 18px 0;
}

.hero-headline .hl {
    background: linear-gradient(transparent 58%, var(--yellow) 58%, var(--yellow) 92%, transparent 92%);
    padding: 0 6px;
}

.hero-desc {
    font-size: 16px;
    color: #475569;
    line-height: 1.7;
    margin: 0;
}

.hero-tag {
    flex-shrink: 0;
    transform-origin: 70px 0;
    animation: swing 3.4s ease-in-out infinite;
}

@keyframes swing {
    0%, 100% { transform: rotate(-5deg); }
    50% { transform: rotate(5deg); }
}

/* 흐르는 띠 */
.ticker {
    overflow: hidden;
    background: var(--ink);
    border-radius: 12px;
    margin: 0 0 22px;
    padding: 9px 0;
}

.ticker-track {
    display: inline-flex;
    white-space: nowrap;
    animation: slide 28s linear infinite;
    font-family: 'Space Mono', monospace;
    font-size: 13px;
    font-weight: 700;
    letter-spacing: 2px;
    color: var(--yellow);
}

.ticker-track span { padding: 0 22px; }
.ticker-track span:nth-child(even) { color: var(--card); }

@keyframes slide {
    from { transform: translateX(0); }
    to { transform: translateX(-50%); }
}

.hero-wrap {
    padding: 0 !important;
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
}

/* ---------- 좌/우 패널 ---------- */
.input-panel, .result-panel {
    background: var(--card) !important;
    border: 2.5px solid var(--ink) !important;
    border-radius: 22px !important;
    padding: 26px !important;
    box-shadow: 7px 7px 0 var(--ink) !important;
    justify-content: flex-start !important;
}

.input-panel > *, .result-panel > * { flex-grow: 0 !important; }

.panel-title h3 {
    margin: 0 0 16px 0 !important;
    font-family: 'Black Han Sans', sans-serif !important;
    font-size: 22px !important;
    font-weight: 400 !important;
    letter-spacing: -0.3px !important;
    color: var(--ink) !important;
    display: flex;
    align-items: center;
    gap: 10px;
}

.panel-title h3::before {
    content: "";
    flex-shrink: 0;
    width: 14px;
    height: 14px;
    margin: 0 4px 0 4px;
    background: var(--orange);
    border: 2.5px solid var(--ink);
    border-radius: 4px;
    transform: rotate(45deg);
}

/* 제목 박스가 도형을 자르지 않게 */
.panel-title,
.panel-title .prose,
.panel-title .md,
.panel-title h3 {
    overflow: visible !important;
    padding-left: 4px !important;
}

/* ---------- 탭: 번호표 스타일 ---------- */
.tab-nav, .tab-wrapper, .tab-container { border-bottom: 2.5px solid var(--ink) !important; }

.tab-nav button, .tab-wrapper button, .tab-container button {
    font-weight: 800 !important;
    font-size: 14px !important;
    padding: 9px 14px !important;
    white-space: nowrap !important;
    color: var(--muted) !important;
    border-radius: 10px 10px 0 0 !important;
}

.tab-nav button.selected, .tab-wrapper button.selected, .tab-container button.selected {
    color: var(--card) !important;
    background: var(--ink) !important;
    border-bottom: none !important;
}

.input-panel .tabitem {
    border: none !important;
    padding: 14px 0 0 0 !important;
    background: transparent !important;
}

.overflow-menu { display: none !important; }

/* ---------- 입력칸 ---------- */
.input-panel .form {
    border: none !important;
    box-shadow: none !important;
    background: transparent !important;
    padding: 0 !important;
}

.input-panel input, .input-panel textarea {
    background: #fffdf7 !important;
    border: 2px solid var(--ink) !important;
    border-radius: 10px !important;
    color: var(--ink) !important;
}

.input-panel input:focus, .input-panel textarea:focus {
    border-color: var(--orange) !important;
    box-shadow: 3px 3px 0 var(--orange) !important;
}

/* ---------- 검색 버튼 ---------- */
button.primary-search-btn {
    white-space: nowrap !important;
    background: var(--orange) !important;
    border: 2.5px solid var(--ink) !important;
    color: #ffffff !important;
    font-weight: 800 !important;
    font-size: 16px !important;
    padding: 13px 20px !important;
    border-radius: 12px !important;
    box-shadow: 4px 4px 0 var(--ink) !important;
    transition: transform 0.12s ease, box-shadow 0.12s ease !important;
    margin-top: 10px !important;
}

button.primary-search-btn:hover {
    transform: translate(-2px, -2px) !important;
    box-shadow: 6px 6px 0 var(--ink) !important;
}

button.primary-search-btn:active {
    transform: translate(3px, 3px) !important;
    box-shadow: 1px 1px 0 var(--ink) !important;
}

/* 사진 업로드 박스 */
.upload-box {
    border-radius: 12px !important;
    overflow: hidden !important;
    background: #fffdf7 !important;
    border: 2px dashed var(--ink) !important;
}
.upload-box img { object-fit: contain !important; }
.upload-box .icon-button-wrapper { display: none !important; }

.tts-box {
    margin-top: 18px !important;
}
/* ---------- 검색 조건 칩 ---------- */
.q-box {
    background: #fffdf7;
    border: 2px solid var(--ink);
    border-radius: 16px;
    padding: 16px 18px;
    margin-bottom: 14px;
}

.q-title {
    font-family: 'Space Mono', monospace;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 2px;
    color: var(--muted);
    margin-bottom: 10px;
}

.chip {
    border: 2px solid var(--ink);
    border-radius: 8px;
    padding: 4px 11px;
    font-size: 13.5px;
    font-weight: 700;
    color: var(--ink);
}

.note-box {
    margin-top: 12px;
    padding: 10px 14px;
    background: var(--card);
    border-left: 5px solid var(--orange);
    border-radius: 6px;
    font-size: 13.5px;
    color: #475569;
    line-height: 1.55;
}

.advice {
    margin-bottom: 14px;
    padding: 11px 16px;
    border: 2px solid var(--ink);
    border-radius: 12px;
    box-shadow: 3px 3px 0 var(--ink);
    font-size: 14px;
    font-weight: 700;
    color: var(--ink);
}

/* ---------- 결과: 보관표(티켓) 카드 ---------- */
.ticket {
    display: flex;
    align-items: stretch;
    background: #fffdf7;
    border: 2.5px solid var(--ink);
    border-radius: 16px;
    overflow: hidden;
    box-shadow: 4px 4px 0 var(--ink);
    transition: transform 0.15s ease, box-shadow 0.15s ease;
}

.ticket:hover {
    transform: translate(-2px, -2px);
    box-shadow: 7px 7px 0 var(--ink);
}

.t-stub {
    width: 62px;
    flex-shrink: 0;
    background: var(--ink);
    color: var(--card);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 4px;
    border-right: 2.5px dashed var(--card);
}

.ticket.first .t-stub { background: var(--orange); border-right-color: var(--ink); }

.t-no {
    font-family: 'Space Mono', monospace;
    font-size: 26px;
    font-weight: 700;
    line-height: 1;
}

.t-lab {
    font-family: 'Space Mono', monospace;
    font-size: 9.5px;
    font-weight: 700;
    letter-spacing: 1.5px;
    opacity: 0.85;
}

.t-img {
    width: 122px;
    flex-shrink: 0;
    background: #efe6d2;
    border-right: 2.5px solid var(--ink);
    display: flex;
}

.t-img img { width: 100%; height: 100%; min-height: 122px; }

.t-body {
    flex: 1;
    min-width: 0;
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
}

.t-name { font-size: 18px; font-weight: 800; color: var(--ink); }
.t-cl { font-size: 12.5px; color: var(--muted); margin-left: 6px; }

.t-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 14px;
    font-size: 13px;
    color: #334155;
}

.t-meta b {
    font-family: 'Space Mono', monospace;
    font-size: 10.5px;
    letter-spacing: 1px;
    color: var(--muted);
    margin-right: 5px;
}

.t-desc {
    font-size: 12.5px;
    color: #475569;
    line-height: 1.5;
    background: #f6efe0;
    border-radius: 8px;
    padding: 7px 10px;
}

.t-score {
    width: 104px;
    flex-shrink: 0;
    padding: 14px 14px 14px 6px;
    display: flex;
    flex-direction: column;
    align-items: flex-end;
    justify-content: center;
    gap: 7px;
}

.t-pct {
    font-family: 'Black Han Sans', sans-serif;
    font-size: 36px;
    line-height: 1;
    color: var(--ink);
}

.t-pct small { font-size: 16px; margin-left: 1px; }

.t-bar {
    width: 100%;
    height: 11px;
    border: 2px solid var(--ink);
    border-radius: 999px;
    background: var(--card);
    overflow: hidden;
}

.t-bar i { display: block; height: 100%; }

.stamp {
    display: inline-block;
    font-family: 'Space Mono', monospace;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.5px;
    color: var(--orange);
    border: 2px solid var(--orange);
    border-radius: 6px;
    padding: 1px 7px;
    margin-left: 8px;
    transform: rotate(-3deg);
    vertical-align: 2px;
}

/* ---------- 빈 화면 ---------- */
.empty {
    text-align: center;
    padding: 50px 16px;
    background: #fffdf7;
    border: 2.5px dashed var(--ink);
    border-radius: 18px;
}

.empty .e-title { font-family: 'Black Han Sans', sans-serif; font-size: 24px; margin: 12px 0 8px; color: var(--ink); }
.empty .e-desc { font-size: 13.5px; color: #475569; line-height: 1.8; }

@media (max-width: 760px) {
    .hero-tag { display: none; }
    .t-img { width: 90px; }
    .t-score { width: 82px; }
}
/* ===== 수정 패치 ===== */

/* 1) 흐르는 띠 글자색: 노랑/흰색 교차 */
.ticker .ticker-track span {
    color: #ffc933 !important;
    background: transparent !important;
}
.ticker .ticker-track span:nth-child(even) {
    color: #fffaf0 !important;
}

/* 2) AI 음성 브리핑 박스 잘림 방지 */
.input-panel > *,
.result-panel > * {
    flex-shrink: 0 !important;
}
.result-panel {
    height: auto !important;
    overflow: visible !important;
}
.tts-box {
    min-height: 150px !important;
    overflow: visible !important;
    background: #fffdf7 !important;
    border: 2px solid var(--ink) !important;
    border-radius: 14px !important;
}

/* 3) 순위 박스 글자색 (2위부터 안 보이던 문제) */
.ticket .t-stub,
.ticket .t-stub div {
    color: #fffaf0 !important;
}

/* 4) 카드 크기 통일 (순위 박스와 일치율 바) */
.ticket {
    flex-shrink: 0 !important;
    min-height: 144px;
}
.t-score {
    width: 112px !important;
}
.t-bar {
    flex: 0 0 11px !important;
    height: 11px !important;
    width: 100% !important;
}
.t-bar i {
    height: 100% !important;
}
/* 카드 레이아웃 개선 */
.t-head {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
}

.t-titles {
    min-width: 0;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 6px;
}

.t-cl {
    display: inline-block;
    margin: 0 !important;
    font-size: 11.5px;
    font-weight: 700;
    color: #475569;
    background: #efe6d2;
    border: 1.5px solid var(--ink);
    border-radius: 999px;
    padding: 1px 10px;
}

.t-score {
    width: 92px !important;
    padding: 0 !important;
    flex-shrink: 0;
    align-items: flex-end;
    justify-content: flex-start;
}

.t-desc {
    display: -webkit-box;
    -webkit-line-clamp: 3;
    -webkit-box-orient: vertical;
    overflow: hidden;
    border-radius: 10px;
    padding: 8px 12px; 
}
/* ===== 안내 카드 간격 정리 ===== */

/* HTML 블록 기본 여백 제거: 카드가 제목과 같은 선에서 시작 */
.result-panel .prose,
.result-panel .html-container,
.result-panel [class*="html"] {
    padding: 0 !important;
}

/* 패널 안 블록 사이 간격 통일 */
.result-panel {
    gap: 14px !important;
}

/* 안내 카드: 패널을 꽉 채우고 내용은 정중앙 */
.empty {
    min-height: 400px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 32px 20px !important;
}

.empty svg {
    display: block;
    margin: 0 auto;
}

.empty .e-title {
    margin: 16px 0 10px !important;
}

.empty .e-desc {
    max-width: 420px;
    line-height: 1.9;
}
"""


# =====================================
# 검색 결과 HTML 카드 빌더
# =====================================

CHIP_COLORS = {
    "item": "#ffc933",
    "color": "#ffb9a0",
    "place": "#b9ecd6",
    "date": "#bfe0ff",
}


def _chip(label: str, value: str, bg: str) -> str:
    return f"<span class='chip' style='background:{bg};'>{esc(label)} · {esc(value)}</span>"


def build_query_summary_html(query: dict, extra_badges: list = None, ai_note: str = "") -> str:
    item_name = query.get("item_name") or "선택 안함"
    color = query.get("color") or "선택 안함"
    place = query.get("place") or "선택 안함"
    lost_date = query.get("lost_date") or "선택 안함"

    chips = [
        _chip("물품", item_name, CHIP_COLORS["item"]),
        _chip("색상", color, CHIP_COLORS["color"]),
        _chip("장소", place, CHIP_COLORS["place"]),
        _chip("분실일", lost_date, CHIP_COLORS["date"]),
    ]

    if extra_badges:
        for label, val in extra_badges:
            chips.append(_chip(label, val, "#ffffff"))

    # ai_note 는 핸들러에서 이미 이스케이프된 안전한 HTML 이라고 가정
    note_html = f"<div class='note-box'>{ai_note}</div>" if ai_note else ""

    return f"""
    <div class="q-box">
        <div class="q-title">ACCEPTED · 접수된 검색 조건</div>
        <div style="display:flex; flex-wrap:wrap; gap:8px;">{''.join(chips)}</div>
        {note_html}
    </div>
    """


def build_advice_html(best_score: float) -> str:
    """최고 일치율에 따른 안내 배너"""
    if best_score >= 80:
        bg, msg = "#b9ecd6", "일치율이 높은 후보가 있어요. 1위 물품부터 확인해 보세요."
    elif best_score >= 50:
        bg, msg = "#bfe0ff", "비슷한 후보를 찾았어요. 사진과 설명을 꼼꼼히 비교해 보세요."
    else:
        bg, msg = "#ffe08a", "일치율이 낮아요. 색상, 장소, 날짜를 더 입력하면 정확도가 올라가요."
    return f"<div class='advice' style='background:{bg};'>{msg}</div>"


def run_matching_and_format(query: dict, extra_badges: list = None, ai_note: str = ""):
    if not os.path.exists(CSV_PATH):
        err_html = (
            "<div class='advice' style='background:#ffb9a0;'>"
            "<b>data/found_items_detail.csv</b> 파일이 없습니다. "
            "먼저 <code>main.py</code>를 실행해 데이터를 수집해 주세요.</div>"
        )
        return err_html, "", None

    top5 = search_top5_items(CSV_PATH, query)
    summary_html = build_query_summary_html(query, extra_badges, ai_note)

    if top5.empty:
        return (
            summary_html,
            "<p style='color:#64748b; text-align:center; padding:40px;'>일치하는 습득물이 없습니다.</p>",
            None,
        )

    summary_html += build_advice_html(float(top5["similarity_score"].max()))

    # TOP 5 결과 카드 생성 (3개 높이만큼 보이고 스크롤)
    cards_html = "<div style='display:flex; flex-direction:column; gap:16px; max-height:600px; overflow-y:auto; padding:4px 8px 8px 2px;'>"

    for rank, (_, item) in enumerate(top5.iterrows(), start=1):
        img_url = str(item.get("fdFilePathImg", "")).strip()
        is_no_img = (not img_url) or (img_url == "nan") or ("no_img" in img_url)
        if not img_url or img_url == "nan":
            img_url = NO_IMG_URL

        prdt_nm = esc(clean(item.get("fdPrdtNm"), "물품명 미상"))
        prdt_cl = esc(clean(item.get("prdtClNm"), ""))
        score = float(item.get("similarity_score", 0.0))
        dep_place = esc(clean(item.get("depPlace"), "보관장소 미상"))
        fd_ymd = esc(clean(item.get("fdYmd")))
        tel_raw = clean(item.get("tel"), "")
        has_tel = len(re.sub(r"\D", "", tel_raw)) >= 7
        tel_html = f"<span><b>TEL</b>{esc(tel_raw)}</span>" if has_tel else ""

        uniq_raw = clean(item.get("uniq"), "").replace("\n", " ")
        uniq = esc(uniq_raw[:170]) + ("..." if len(uniq_raw) > 170 else "")

        is_first = (rank == 1)
        stamp = "<span class='stamp'>BEST</span>" if is_first else ""
        cl_html = f"<span class='t-cl'>{prdt_cl}</span>" if prdt_cl else ""
        bar_color = "#ff5a1f" if score >= 80 else ("#ffc933" if score >= 50 else "#cfc6b0")
        fit = "contain" if is_no_img else "cover"

        cards_html += f"""
        <div class="ticket{' first' if is_first else ''}">
            <div class="t-stub">
                <div class="t-no">{rank:02d}</div>
                <div class="t-lab">RANK</div>
            </div>
            <div class="t-img">
                <img src="{esc(img_url)}" alt="{prdt_nm}" style="object-fit:{fit};" />
            </div>
            <div class="t-body">
                <div class="t-head">
                    <div class="t-titles">
                        <div><span class="t-name">{prdt_nm}</span>{stamp}</div>
                        {cl_html}
                    </div>
                    <div class="t-score">
                        <div class="t-pct">{score:.0f}<small>%</small></div>
                        <div class="t-bar"><i style="width:{min(score, 100)}%; background:{bar_color};"></i></div>
                    </div>
                </div>
                <div class="t-meta">
                    <span><b>PLACE</b>{dep_place}</span>
                    <span><b>DATE</b>{fd_ymd}</span>
                    {tel_html}
                </div>
                <div class="t-desc">{uniq if uniq else '상세 설명 없음'}</div>
            </div>
        </div>
        """

    cards_html += "</div>"

    # TTS 음성 안내 생성
    best = top5.iloc[0]
    tts_text = (
        f"분실물 검색 결과 총 {len(top5)}건의 후보를 찾았습니다. "
        f"가장 유사한 1위 물품은 일치율 {best['similarity_score']}퍼센트의 "
        f"{best['fdPrdtNm']}이며, 현재 {best['depPlace']}에 보관 중입니다."
    )
    tts_audio_path = text_to_speech(tts_text, output_wav="data/gradio_tts_out.wav")

    return summary_html, cards_html, (tts_audio_path if tts_audio_path else None)


# =====================================
# 4가지 멀티모달 핸들러
# =====================================

def search_by_text(item_name, color, place, lost_date):
    query = {
        "item_name": item_name or "",
        "color": color or "",
        "place": place or "",
        "lost_date": lost_date or "",
    }
    return run_matching_and_format(query)


def search_by_image(image_path, place, lost_date):
    if not image_path:
        warn = "<div class='advice' style='background:#ffe08a;'>분실물 사진을 먼저 업로드해 주세요.</div>"
        return warn, "", None

    info = analyze_lost_item_image(image_path)
    query = {
        "item_name": info.get("item_name", ""),
        "color": info.get("color", ""),
        "place": place or "",
        "lost_date": lost_date or "",
        "features": info.get("features", ""),
    }
    ai_note = f"<b>AI 시각 특징 분석:</b> {esc(info.get('features', ''))}"
    return run_matching_and_format(query, None, ai_note)


def search_by_voice(audio_path):
    if not audio_path:
        warn = "<div class='advice' style='background:#ffe08a;'>마이크로 음성을 녹음하거나 오디오 파일을 업로드해 주세요.</div>"
        return warn, "", None

    recognized_text = speech_to_text(audio_path)
    if not recognized_text:
        warn = "<div class='advice' style='background:#ffb9a0;'>음성을 인식하지 못했습니다. 다시 시도해 주세요.</div>"
        return warn, "", None

    query = parse_speech_to_query(recognized_text)
    ai_note = f"<b>음성 인식 원문:</b> “{esc(recognized_text)}”"
    return run_matching_and_format(query, None, ai_note)


def search_by_document(doc_file):
    if not doc_file:
        warn = "<div class='advice' style='background:#ffe08a;'>분실물 신고서 파일(PDF/이미지)을 업로드해 주세요.</div>"
        return warn, "", None

    file_path = doc_file if isinstance(doc_file, str) else doc_file.name
    parsed = analyze_lost_report_document(file_path)

    query = {
        "item_name": parsed.get("item_name", ""),
        "color": parsed.get("color", ""),
        "place": parsed.get("place", ""),
        "lost_date": parsed.get("lost_date", ""),
    }
    raw_preview = parsed.get("raw_text", "").replace("\n", " ")[:140]
    ai_note = f"<b>신고서 추출 텍스트:</b> {esc(raw_preview)}..."
    return run_matching_and_format(query, None, ai_note)

def show_tts_when_ready(fn):
    """결과에 음성이 있을 때만 음성 박스를 보여줌"""
    def inner(*args, **kwargs):
        summary, cards, tts = fn(*args, **kwargs)
        return summary, cards, gr.update(value=tts, visible=bool(tts))
    return inner
# =====================================
# 초기 안내 화면 / 헤더 HTML
# =====================================
EMPTY_STATE_HTML = """
<div class="empty">
    <svg width="64" height="64" viewBox="0 0 64 64" fill="none">
        <path d="M32 4 V14" stroke="#17233b" stroke-width="3" stroke-linecap="round"/>
        <rect x="12" y="14" width="40" height="44" rx="8" fill="#ffc933" stroke="#17233b" stroke-width="3"/>
        <circle cx="32" cy="25" r="5" fill="#fffaf0" stroke="#17233b" stroke-width="3"/>
        <path d="M22 40 H42 M22 48 H36" stroke="#17233b" stroke-width="3" stroke-linecap="round"/>
    </svg>
    <div class="e-title">아직 접수된 분실물이 없어요</div>
    <div class="e-desc">
        텍스트뿐 아니라 <b>사진 · 음성 · 신고서(PDF/이미지)</b>로도 접수할 수 있어요.<br/>
        AI가 특징을 분석해 가장 유사한 분실물 TOP 5를 찾아드립니다.
    </div>
</div>
"""

_TICKER_ITEMS = ["WALLET", "EARPHONES", "UMBRELLA", "KEYS", "PHONE", "BAG", "WATCH", "GLOVES", "HAT", "JACKET", "SCARF", "GLASSES"]
_TICKER = "".join(f"<span>{t}</span><span>/</span>" for t in _TICKER_ITEMS)

HEADER_HTML = f"""
<div class="site-header">
    <div class="brand">
        <div class="brand-mark">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#17233b" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="10.5" cy="10.5" r="6.5"></circle>
                <line x1="21" y1="21" x2="15.6" y2="15.6"></line>
            </svg>
        </div>
        <div class="brand-name"><span class="brand-ai">AI</span>유실물 센터</div>
    </div>
    <div class="brand-tag">MULTIMODAL · LOST &amp; FOUND</div>
</div>

<div class="hero">
    <div>
        <div class="hero-eyebrow">AI LOST &amp; FOUND CENTER</div>
        <h1 class="hero-headline">아 맞다!<br/><span class="hl">내꺼!</span></h1>
        <p class="hero-desc">사진 · 음성 · 신고서 · 텍스트, 편한 방식으로 접수하세요.<br/>전국 습득물 중 가장 비슷한 물건을 찾아드립니다.</p>
    </div>
    <svg class="hero-tag" viewBox="0 0 140 200" width="140" height="200">
        <path d="M70 0 V40" stroke="#17233b" stroke-width="3"/>
        <path d="M30 40 H110 a10 10 0 0 1 10 10 V176 a10 10 0 0 1 -10 10 H30 a10 10 0 0 1 -10 -10 V50 a10 10 0 0 1 10 -10 Z" fill="#ff5a1f" stroke="#17233b" stroke-width="3"/>
        <circle cx="70" cy="60" r="8" fill="#f3ecde" stroke="#17233b" stroke-width="3"/>
        <text x="70" y="112" text-anchor="middle" font-family="Black Han Sans, sans-serif" font-size="22" fill="#fffaf0">주인</text>
        <text x="70" y="144" text-anchor="middle" font-family="Black Han Sans, sans-serif" font-size="22" fill="#17233b">찾아요!</text>
    </svg>
</div>

<div class="ticker"><div class="ticker-track">{_TICKER}{_TICKER}</div></div>
"""


# =====================================
# Gradio UI 구성
# =====================================
theme = gr.themes.Soft(primary_hue="orange", neutral_hue="stone").set(
    block_title_background_fill="transparent",
    block_title_padding="0",
    block_title_text_color="#17233b",
    block_title_text_weight="700",
    block_label_background_fill="transparent",
    block_label_text_color="#17233b",
    block_shadow="none",
    input_shadow="none",
    input_background_fill="#fffdf7",
    input_border_color="#17233b",
    input_border_width="2px",
    input_background_fill_focus="#fffdf7",
    input_border_color_focus="#ff5a1f",
)

with gr.Blocks(title="AI 유실물 센터") as demo:

    gr.HTML(HEADER_HTML, elem_classes=["hero-wrap"])

    with gr.Row(equal_height=True):
        # 좌측: 접수 창구
        with gr.Column(scale=5, elem_classes=["input-panel"]):
            gr.Markdown("### 접수 창구", elem_classes=["panel-title"])

            with gr.Tabs():
                # 1. 텍스트 검색
                with gr.Tab("텍스트"):
                    t_item = gr.Textbox(label="분실 물품명", placeholder="예: 카드 지갑, 장갑, 모자")
                    t_color = gr.Textbox(label="대표 색상", placeholder="예: 검정, 회색, 파랑")
                    t_place = gr.Textbox(label="분실 장소", placeholder="예: 인하대학교, 목동실내빙상장")
                    t_date = gr.DateTime(label="분실 날짜", include_time=False, type="string")
                    btn_text = gr.Button("접수하고 찾기", elem_classes=["primary-search-btn"])

                # 2. 사진 분석 검색
                with gr.Tab("사진"):
                    gr.Markdown("**분실물 사진**")
                    i_img = gr.Image(
                        type="filepath",
                        show_label=False,
                        height=240,
                        sources=["upload", "clipboard"],
                        elem_classes=["upload-box"],
                    )
                    i_place = gr.Textbox(label="분실 장소 (선택)", placeholder="예: 목동실내빙상장")
                    i_date = gr.DateTime(label="분실 날짜 (선택)", include_time=False, type="string")
                    btn_img = gr.Button("분석하고 찾기", elem_classes=["primary-search-btn"])

                # 3. 음성 검색
                with gr.Tab("음성"):
                    gr.Markdown(
                        "<div style='font-size:13px; color:#17233b; background:#ffe9a8; border:2px solid #17233b; padding:10px 12px; border-radius:10px; margin-bottom:8px;'>"
                        "<b>예시</b> “인하대학교에서 검정색 카드 지갑을 잃어버렸어요”</div>"
                    )
                    v_audio = gr.Audio(
                        sources=["microphone", "upload"],
                        type="filepath",
                        label="마이크 녹음 또는 음성 파일 업로드",
                    )
                    btn_voice = gr.Button("인식하고 찾기", elem_classes=["primary-search-btn"])

                # 4. 신고서 OCR 검색
                with gr.Tab("문서"):
                    gr.Markdown(
                        "<div style='font-size:13px; color:#17233b; background:#ffe9a8; border:2px solid #17233b; padding:10px 12px; border-radius:10px; margin-bottom:8px;'>"
                        "분실물 신고서 <b>PDF 또는 촬영 이미지(.jpg, .png)</b>를 올리면 자동으로 검색합니다.</div>"
                    )
                    d_file = gr.File(
                        file_types=[".pdf", ".png", ".jpg", ".jpeg"],
                        label="신고서 파일 업로드",
                    )
                    btn_doc = gr.Button("분석하고 찾기", elem_classes=["primary-search-btn"])

        # 우측: 보관표 결과
        with gr.Column(scale=7, elem_classes=["result-panel"]):
            gr.Markdown("### 매칭된 분실물 TOP 5", elem_classes=["panel-title"])
            out_summary = gr.HTML(value="")
            out_cards = gr.HTML(value=EMPTY_STATE_HTML)
            out_tts = gr.Audio(
                label="AI 음성 브리핑",
                autoplay=True,
                interactive=False,
                visible=False,
                elem_classes=["tts-box"],
            )

    outputs = [out_summary, out_cards, out_tts]

    btn_text.click(fn=show_tts_when_ready(search_by_text), inputs=[t_item, t_color, t_place, t_date], outputs=outputs, show_progress="full")
    btn_img.click(fn=show_tts_when_ready(search_by_image), inputs=[i_img, i_place, i_date], outputs=outputs, show_progress="full")
    btn_voice.click(fn=show_tts_when_ready(search_by_voice), inputs=[v_audio], outputs=outputs, show_progress="full")
    btn_doc.click(fn=show_tts_when_ready(search_by_document), inputs=[d_file], outputs=outputs, show_progress="full")

if __name__ == "__main__":
    demo.launch(inbrowser=True, css=CUSTOM_CSS, theme=theme)
