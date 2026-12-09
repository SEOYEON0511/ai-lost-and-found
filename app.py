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
# 커스텀 CSS (모던 SaaS 대시보드 스타일)
# =====================================
CUSTOM_CSS = """
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css');

/* ---------- 전체 배경 / 폰트 ---------- */
html, body, gradio-app, .gradio-container, .main, .app {
    background-color: #f4f6fb !important;
}

html, body {
    min-height: 100vh !important;
    margin: 0 !important;
}

body, .gradio-container {
    font-family: 'Pretendard', -apple-system, BlinkMacSystemFont, system-ui, Roboto, sans-serif !important;
    color: #1e293b !important;
    word-break: keep-all;          /* 한글 단어 단위 줄바꿈 */
    overflow-wrap: anywhere;       /* 긴 ID/URL은 넘치지 않게 */
}

.gradio-container {
    max-width: 1360px !important;
    margin: 0 auto !important;
    padding: 24px !important;
}

/* 하단 "API를 통해 사용 · Gradio로 제작됨 · 설정" 숨김 */
footer {
    display: none !important;
}

/* ---------- 상단 로고 바 ---------- */
.site-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 16px;
    padding: 14px 22px;
    box-shadow: 0 4px 20px rgba(15, 23, 42, 0.04);
}

.brand {
    display: flex;
    align-items: center;
    gap: 12px;
}

.brand-mark {
    width: 42px;
    height: 42px;
    border-radius: 12px;
    background: linear-gradient(135deg, #2563eb 0%, #4f46e5 100%);
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 6px 14px rgba(37, 99, 235, 0.32);
}

.brand-name {
    font-size: 22px;
    font-weight: 800;
    letter-spacing: -0.6px;
    color: #0f172a;
    line-height: 1;
}

.brand-name .brand-ai {
    background: linear-gradient(135deg, #2563eb, #4f46e5);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
    margin-right: 4px;
}

.brand-tag {
    font-size: 12px;
    font-weight: 600;
    color: #64748b;
    background: #f1f5f9;
    border: 1px solid #e2e8f0;
    padding: 5px 12px;
    border-radius: 999px;
    letter-spacing: 0.2px;
}

/* ---------- 히어로 (박스 없이 밝게) ---------- */
.hero {
    text-align: center;
    padding: 44px 16px 36px;
    background:
        radial-gradient(ellipse 60% 70% at 50% 0%, rgba(59, 130, 246, 0.14), transparent 70%);
}

.hero-eyebrow {
    display: inline-block;
    font-size: 12.5px;
    font-weight: 700;
    color: #2563eb;
    background: #eff6ff;
    border: 1px solid #bfdbfe;
    padding: 5px 14px;
    border-radius: 999px;
    margin-bottom: 16px;
}

.hero-headline {
    font-size: clamp(26px, 4vw, 38px);
    font-weight: 800;
    letter-spacing: -1px;
    line-height: 1.3;
    color: #0f172a;
    margin: 0 0 12px 0;
}

.hero-headline .grad {
    background: linear-gradient(135deg, #2563eb 0%, #7c3aed 100%);
    -webkit-background-clip: text;
    background-clip: text;
    color: transparent;
}

.hero-desc {
    font-size: 15.5px;
    color: #64748b;
    line-height: 1.7;
    margin: 0;
}

/* ---------- 좌/우 패널 공통 ---------- */
.input-panel, .result-panel {
    background: #ffffff !important;
    border-radius: 18px !important;
    padding: 24px !important;
    border: 1px solid #e2e8f0 !important;
    box-shadow: 0 4px 20px rgba(15, 23, 42, 0.04) !important;
}
.input-panel,
.result-panel {
    justify-content: flex-start !important;
}

/* 안쪽 블록이 남는 공간을 차지하지 않게 */
.input-panel > *,
.result-panel > * {
    flex-grow: 0 !important;
}

.result-panel {
    justify-content: flex-start !important;
}

/* 두 패널 제목 정렬 */
.panel-title h3 {
    margin: 0 0 14px 0 !important;
    font-size: 17px !important;
    font-weight: 800 !important;
    line-height: 1.3 !important;
}

/* ---------- 탭 ---------- */
.tab-nav button,
.tab-wrapper button,
.tab-container button {
    font-weight: 600 !important;
    font-size: 13.5px !important;
    padding: 8px 12px !important;
    white-space: nowrap !important;
}

.tab-nav button.selected,
.tab-wrapper button.selected,
.tab-container button.selected {
    color: #2563eb !important;
    border-bottom: 2.5px solid #2563eb !important;
    background: #eff6ff !important;
    border-radius: 10px 10px 0 0 !important;
}

/* 탭 안쪽 이중 테두리 제거 */
.input-panel .tabitem {
    border: none !important;
    padding: 12px 0 0 0 !important;
    background: transparent !important;
}

/* '더보기(…)' 메뉴 숨김 */
.overflow-menu {
    display: none !important;
}

/* ---------- 검색 버튼 ---------- */
button.primary-search-btn {
    white-space: nowrap !important;
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%) !important;
    border: none !important;
    color: white !important;
    font-weight: 700 !important;
    font-size: 15px !important;
    padding: 12px 20px !important;
    border-radius: 12px !important;
    box-shadow: 0 4px 12px rgba(37, 99, 235, 0.28) !important;
    transition: all 0.2s ease !important;
    margin-top: 8px !important;
}

button.primary-search-btn:hover {
    transform: translateY(-1px) !important;
    box-shadow: 0 6px 16px rgba(37, 99, 235, 0.38) !important;
}

/* ---------- 결과 카드 hover ---------- */
.result-card {
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}

.result-card:hover {
    transform: translateY(-2px);
    box-shadow: 0 10px 24px rgba(15, 23, 42, 0.10) !important;
}

/* ---------- 음성 브리핑 (결과 하단, 컴팩트) ---------- */
.tts-box {
    margin-top: 16px !important;
}

/* 탭 안 입력 영역 여백/테두리 정리 */
.input-panel .form {
    border: none !important;
    box-shadow: none !important;
    background: transparent !important;
    padding: 0 !important;
}

.input-panel input,
.input-panel textarea {
    background: #f1f5f9 !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 10px !important;
}

.input-panel input:focus,
.input-panel textarea:focus {
    background: #ffffff !important;
    border-color: #3b82f6 !important;
    box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.15) !important;
}

.hero-wrap {
    padding: 0 !important;
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
}

/* 사진 업로드 박스 */
.upload-box {
    border-radius: 12px !important;
    overflow: hidden !important;
    background: #f1f5f9 !important;
    border: 1px dashed #cbd5e1 !important;
}

.upload-box img {
    object-fit: contain !important;
}

/* 사진 박스 위 아이콘 숨김 */
.upload-box .icon-button-wrapper {
    display: none !important;
}

"""



# =====================================
# 검색 결과 HTML 카드 빌더
# =====================================

def _chip(label: str, value: str, bg: str, border: str, color: str) -> str:
    return (
        f"<span style='background:{bg}; border:1px solid {border}; color:{color}; "
        f"padding:5px 13px; border-radius:999px; font-size:13.5px; font-weight:600;'>"
        f"{esc(label)}: {esc(value)}</span>"
    )


def build_query_summary_html(query: dict, extra_badges: list = None, ai_note: str = "") -> str:
    item_name = query.get("item_name") or "선택 안함"
    color = query.get("color") or "선택 안함"
    place = query.get("place") or "선택 안함"
    lost_date = query.get("lost_date") or "선택 안함"

    chips = [
        _chip("물품", item_name, "#eff6ff", "#bfdbfe", "#1d4ed8"),
        _chip("색상", color, "#f5f3ff", "#ddd6fe", "#6d28d9"),
        _chip("장소", place, "#ecfdf5", "#a7f3d0", "#047857"),
        _chip("분실일", lost_date, "#fffbeb", "#fde68a", "#b45309"),
    ]

    if extra_badges:
        for label, val in extra_badges:
            chips.append(
                "<span style='background:#f1f5f9; border:1px solid #cbd5e1; color:#334155; "
                "padding:5px 12px; border-radius:999px; font-size:13px; font-weight:500;'>"
                f"<b style='color:#0f172a;'>{esc(label)}:</b> {esc(val)}</span>"
            )

    # ai_note 는 핸들러에서 이미 이스케이프된 안전한 HTML 이라고 가정
    note_html = ""
    if ai_note:
        note_html = f"""
        <div style="margin-top:12px; padding:10px 14px; background:#f8fafc; border-left:3.5px solid #3b82f6; border-radius:6px; font-size:13.5px; color:#475569; line-height:1.5;">
            {ai_note}
        </div>
        """

    return f"""
    <div style="background:#ffffff; border:1px solid #e2e8f0; border-radius:16px; padding:18px 20px; margin-bottom:16px; box-shadow:0 2px 10px rgba(15,23,42,0.03);">
        <div style="font-size:13px; font-weight:700; color:#64748b; text-transform:uppercase; letter-spacing:0.6px; margin-bottom:10px;">
            AI 추출 검색 조건
        </div>
        <div style="display:flex; flex-wrap:wrap; gap:8px;">
            {''.join(chips)}
        </div>
        {note_html}
    </div>
    """
def build_advice_html(best_score: float) -> str:
    """최고 일치율에 따른 안내 배너"""
    if best_score >= 80:
        bg, bd, fg = "#ecfdf5", "#a7f3d0", "#047857"
        msg = "일치율이 높은 후보가 있어요. 1위 물품부터 확인해 보세요."
    elif best_score >= 50:
        bg, bd, fg = "#eff6ff", "#bfdbfe", "#1d4ed8"
        msg = "비슷한 후보를 찾았어요. 사진과 설명을 꼼꼼히 비교해 보세요."
    else:
        bg, bd, fg = "#fffbeb", "#fde68a", "#b45309"
        msg = "일치율이 낮아요. 색상, 장소, 날짜를 더 입력하면 정확도가 올라가요."
    return (
        f"<div style='margin-bottom:14px; padding:11px 16px; background:{bg}; border:1px solid {bd}; "
        f"color:{fg}; border-radius:12px; font-size:13.5px; font-weight:600;'>{msg}</div>"
    )

def run_matching_and_format(query: dict, extra_badges: list = None, ai_note: str = ""):
    if not os.path.exists(CSV_PATH):
        err_html = (
            "<div style='padding:20px; background:#fef2f2; color:#b91c1c; border-radius:12px;'>"
            "<b>data/found_items_detail.csv</b> 파일이 없습니다. "
            "먼저 <code>main.py</code>를 실행해 데이터를 수집해 주세요.</div>"
        )
        return err_html, "", None

    top5 = search_top5_items(CSV_PATH, query)
    summary_html = build_query_summary_html(query, extra_badges, ai_note)
    if not top5.empty:
        best_score = float(top5["similarity_score"].max())
        summary_html += build_advice_html(best_score)
        
    if top5.empty:
        return (
            summary_html,
            "<p style='color:#64748b; text-align:center; paddsing:40px;'>일치하는 습득물이 없습니다.</p>",
            None,
        )

    # TOP 5 결과 카드 생성
    cards_html = "<div style='display:flex; flex-direction:column; gap:14px; max-height:600px; overflow-y:auto; padding:4px 6px 4px 2px;'>"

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
        tel_html = f"<span><b>연락처</b> {esc(tel_raw)}</span>" if has_tel else ""

        uniq_raw = clean(item.get("uniq"), "").replace("\n", " ")
        uniq = esc(uniq_raw[:170]) + ("..." if len(uniq_raw) > 170 else "")

        # 1위 강조 스타일
        is_first = (rank == 1)
        card_border = "2px solid #3b82f6" if is_first else "1px solid #e2e8f0"
        card_bg = "linear-gradient(to right, #ffffff, #f8faff)" if is_first else "#ffffff"
        rank_badge = (
            "<span style='background:linear-gradient(135deg,#2563eb,#4f46e5); color:#fff; font-size:12px; font-weight:800; padding:3px 10px; border-radius:8px; letter-spacing:0.3px;'>1위 BEST MATCH</span>"
            if is_first else
            f"<span style='background:#f1f5f9; color:#475569; font-size:12px; font-weight:700; padding:3px 10px; border-radius:8px;'>{rank}위</span>"
        )

        # 유사도 프로그레스 바 색상
        bar_color = "#2563eb" if score >= 80 else ("#0ea5e9" if score >= 50 else "#94a3b8")
        cl_html = f"<span style='font-size:12.5px; color:#64748b;'>({prdt_cl})</span>" if prdt_cl else ""

        cards_html += f"""
        <div class="result-card" style="border:{card_border}; background:{card_bg}; border-radius:16px; padding:18px; display:flex; gap:18px; align-items:stretch; box-shadow:0 4px 14px rgba(15,23,42,0.04);">
            <!-- 좌측 썸네일 -->
            <div style="width:136px; height:136px; border-radius:12px; overflow:hidden; border:1px solid #e2e8f0; background:#f8fafc; flex-shrink:0;">
                <img src="{esc(img_url)}" alt="{prdt_nm}" style="width:100%; height:100%; object-fit:{'contain' if is_no_img else 'cover'};" />
            </div>

            <!-- 우측 상세 정보 -->
            <div style="flex:1; display:flex; flex-direction:column; justify-content:space-between; min-width:0;">
                <div>
                    <!-- 상단 타이틀 및 점수 -->
                    <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:6px;">
                        <div style="display:flex; align-items:center; gap:8px; flex-wrap:wrap;">
                            {rank_badge}
                            <span style="font-size:18px; font-weight:800; color:#0f172a;">{prdt_nm}</span>
                            {cl_html}
                        </div>
                        <div style="display:flex; align-items:center; gap:8px;">
                            <span style="font-size:13px; font-weight:700; color:{bar_color};">일치율 {score:.1f}%</span>
                            <div style="width:80px; height:7px; background:#e2e8f0; border-radius:999px; overflow:hidden;">
                                <div style="width:{min(score, 100)}%; height:100%; background:{bar_color}; border-radius:999px;"></div>
                            </div>
                        </div>
                    </div>

                    <!-- 메타 정보 -->
                    <div style="display:flex; flex-wrap:wrap; gap:6px 16px; font-size:13.5px; color:#334155; margin-bottom:10px;">
                        <span><b>보관기관</b> {dep_place}</span>
                        <span><b>습득일</b> {fd_ymd}</span>
                        {tel_html}
                    </div>
                </div>

                <!-- 하단 상세 설명 박스 -->
                <div style="background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px; padding:9px 12px; font-size:13px; color:#475569; line-height:1.45;">
                    {uniq if uniq else '상세 설명 없음'}
                </div>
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
        warn = "<div style='padding:16px; background:#fffbeb; color:#b45309; border-radius:12px;'>분실물 사진을 먼저 업로드해 주세요.</div>"
        return warn, "", None

    info = analyze_lost_item_image(image_path)
    query = {
        "item_name": info.get("item_name", ""),
        "color": info.get("color", ""),
        "place": place or "",
        "lost_date": lost_date or "",
        "features": info.get("features", "")
    }
    ai_note = f"<b>AI 시각 특징 분석:</b> {esc(info.get('features', ''))}"
    return run_matching_and_format(query, None, ai_note)


def search_by_voice(audio_path):
    if not audio_path:
        warn = "<div style='padding:16px; background:#fffbeb; color:#b45309; border-radius:12px;'>마이크로 음성을 녹음하거나 오디오 파일을 업로드해 주세요.</div>"
        return warn, "", None

    recognized_text = speech_to_text(audio_path)
    if not recognized_text:
        warn = "<div style='padding:16px; background:#fef2f2; color:#b91c1c; border-radius:12px;'>음성을 인식하지 못했습니다. 다시 시도해 주세요.</div>"
        return warn, "", None

    query = parse_speech_to_query(recognized_text)
    ai_note = f"<b>음성 인식 원문:</b> “{esc(recognized_text)}”"
    return run_matching_and_format(query, None, ai_note)


def search_by_document(doc_file):
    if not doc_file:
        warn = "<div style='padding:16px; background:#fffbeb; color:#b45309; border-radius:12px;'>분실물 신고서 파일(PDF/이미지)을 업로드해 주세요.</div>"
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


# =====================================
# 초기 안내 화면 HTML
# =====================================
EMPTY_STATE_HTML = """
<div style="text-align:center; padding:56px 16px; background:#f8fafc; border:1.5px dashed #cbd5e1; border-radius:16px; color:#64748b;">
    <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke="#3b82f6" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="display:block; margin:0 auto 12px;">
        <circle cx="11" cy="11" r="7"></circle>
        <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
    </svg>
    <div style="font-size:16px; font-weight:700; color:#334155; margin-bottom:8px; white-space:nowrap;">
        분실물을 조회하세요
    </div>
    <div style="font-size:12.5px; line-height:1.8; white-space:nowrap;">
        <div>텍스트뿐 아니라 <b>사진, 음성, 신고서(PDF/이미지)</b>로도 검색할 수 있어요</div>
        <div>AI가 특징을 분석해 가장 유사한 습득물 TOP 5를 찾아드립니다</div>
    </div>
</div>
"""


# =====================================
# Gradio UI 구성
# =====================================
theme = gr.themes.Soft(primary_hue="blue", neutral_hue="slate").set(
    block_title_background_fill="transparent",
    block_title_padding="0",
    block_title_text_color="#475569",
    block_title_text_weight="600",
    block_label_background_fill="transparent",
    block_label_text_color="#475569",
    block_shadow="none",
    input_shadow="none",
    input_background_fill="#f1f5f9",
    input_border_color="#cbd5e1",
    input_border_width="1px",
    input_background_fill_focus="#ffffff",
    input_border_color_focus="#3b82f6",
)

with gr.Blocks(title="AI 유실물 센터") as demo:

    # 상단 로고 바 + 히어로
    gr.HTML(
        """
        <div class="site-header">
            <div class="brand">
                <div class="brand-mark">
                    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                        <circle cx="10.5" cy="10.5" r="6.5"></circle>
                        <line x1="21" y1="21" x2="15.6" y2="15.6"></line>
                        <path d="M8 10.5l2 2 3.5-4"></path>
                    </svg>
                </div>
                <div class="brand-name"><span class="brand-ai">AI</span>유실물 센터</div>
            </div>
            <div class="brand-tag">Lost &amp; Found AI</div>
        </div>

        <div class="hero">
            <div class="hero-eyebrow">멀티모달 AI 분실물 매칭</div>
            <h1 class="hero-headline"> 아 맞다 ! <span class="grad"> 내꺼 !</span></h1>

        </div>
        """,
        elem_classes=["hero-wrap"],
    )

    with gr.Row(equal_height=True):
        # 좌측 입력 패널 (비율 5)
        with gr.Column(scale=5, elem_classes=["input-panel"]):
            gr.Markdown("### 검색 방식 선택", elem_classes=["panel-title"])

            with gr.Tabs():
                # 1. 텍스트 검색
                with gr.Tab("텍스트"):
                    t_item = gr.Textbox(label="분실 물품명", placeholder="예: 카드 지갑, 장갑, 모자")
                    t_color = gr.Textbox(label="대표 색상", placeholder="예: 검정, 회색, 파랑")
                    t_place = gr.Textbox(label="분실 장소", placeholder="예: 인하대학교, 목동실내빙상장")
                    t_date = gr.DateTime(label="분실 날짜", include_time=False, type="string")
                    btn_text = gr.Button("검색", elem_classes=["primary-search-btn"])

                # 2. 사진 분석 검색
                with gr.Tab("사진"):
                    gr.Markdown("**분실물 사진** (동일 모델 사진도 괜찮아요)")
                    i_img = gr.Image(
                        type="filepath",
                        show_label=False,
                        height=240,
                        sources=["upload", "clipboard"],
                        elem_classes=["upload-box"],
                    )
                    i_place = gr.Textbox(label="분실 장소 (선택)", placeholder="예: 목동실내빙상장")
                    i_date = gr.DateTime(label="분실 날짜 (선택)", include_time=False, type="string")
                    btn_img = gr.Button("분석 후 검색", elem_classes=["primary-search-btn"])

                # 3. 음성 검색
                with gr.Tab("음성"):
                    gr.Markdown(
                        "<div style='font-size:13px; color:#475569; background:#f1f5f9; padding:10px 12px; border-radius:10px; margin-bottom:8px;'>"
                        "<b>예시:</b> “인하대학교에서 검정색 카드 지갑을 잃어버렸어요”</div>"
                    )
                    v_audio = gr.Audio(
                        sources=["microphone", "upload"],
                        type="filepath",
                        label="마이크 녹음 또는 음성 파일 업로드",
                    )
                    btn_voice = gr.Button("인식 후 검색", elem_classes=["primary-search-btn"])

                # 4. 신고서 OCR 검색
                with gr.Tab("문서"):
                    gr.Markdown(
                        "<div style='font-size:13px; color:#475569; background:#f1f5f9; padding:10px 12px; border-radius:10px; margin-bottom:8px;'>"
                        "분실물 신고서 <b>PDF 또는 촬영 이미지(.jpg, .png)</b>를 올리면 자동으로 항목을 추출합니다.</div>"
                    )
                    d_file = gr.File(
                        file_types=[".pdf", ".png", ".jpg", ".jpeg"],
                        label="신고서 파일 업로드",
                    )
                    btn_doc = gr.Button("분석 후 검색", elem_classes=["primary-search-btn"])

        # 우측 결과 패널 (비율 7)
        with gr.Column(scale=7, elem_classes=["result-panel"]):
            gr.Markdown("### 실시간 AI 매칭 결과 (TOP 5)", elem_classes=["panel-title"])
            out_summary = gr.HTML(value="")
            out_cards = gr.HTML(value=EMPTY_STATE_HTML)
            out_tts = gr.Audio(
                label="AI 음성 브리핑",
                autoplay=True,
                interactive=False,
                elem_classes=["tts-box"],
            )

    outputs = [out_summary, out_cards, out_tts]

    btn_text.click(fn=search_by_text, inputs=[t_item, t_color, t_place, t_date], outputs=outputs, show_progress="full")
    btn_img.click(fn=search_by_image, inputs=[i_img, i_place, i_date], outputs=outputs, show_progress="full")
    btn_voice.click(fn=search_by_voice, inputs=[v_audio], outputs=outputs, show_progress="full")
    btn_doc.click(fn=search_by_document, inputs=[d_file], outputs=outputs, show_progress="full")


if __name__ == "__main__":
    demo.launch(inbrowser=True, css=CUSTOM_CSS, theme=theme)

