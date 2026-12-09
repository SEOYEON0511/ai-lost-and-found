import os
import re
import json
import pandas as pd
from datetime import datetime
from difflib import SequenceMatcher
from dotenv import load_dotenv
from openai import AzureOpenAI

load_dotenv()
 
aoai_client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
)
DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini")


# =====================================
# 1. 한국어 유의어(동의어) 확장 사전
# =====================================

ITEM_SYNONYMS = [
    {"카드지갑", "카드 지갑", "지갑", "반지갑", "장지갑", "명함지갑", "동전지갑"},
    {"이어폰", "무선이어폰", "무선 이어폰", "에어팟", "버즈", "헤드폰", "헤드셋"},
    {"휴대폰", "핸드폰", "스마트폰", "아이폰", "갤럭시", "폰"},
    {"가방", "백팩", "에코백", "숄더백", "크로스백", "파우치", "쇼핑백", "서류가방"},
    {"모자", "볼캡", "비니", "버킷햇", "캡모자"},
    {"장갑", "아이스하키 장갑", "방한장갑", "가죽장갑", "니트장갑"},
    {"신분증", "주민등록증", "운전면허증", "학생증", "여권", "사원증"},
    {"카드", "체크카드", "신용카드", "교통카드", "삼성페이"},
    {"우산", "장우산", "양산", "접이식우산"},
    {"열쇠", "차키", "스마트키", "열쇠고리", "키링"},
    {"안경", "선글라스", "안경집"},
    {"시계", "스마트워치", "애플워치", "갤럭시워치", "손목시계"},
]

COLOR_SYNONYMS = [
    {"검정", "검정색", "검은색", "블랙", "흑색", "다크"},
    {"흰색", "하양", "하얀색", "화이트", "백색", "아이보리", "크림"},
    {"회색", "그레이", "은색", "실버", "차콜", "암회색"},
    {"파랑", "파란색", "블루", "네이비", "남색", "청색", "하늘색", "코발트"},
    {"빨강", "빨간색", "레드", "적색", "분홍", "핑크", "와인", "버건디"},
    {"갈색", "브라운", "베이지", "카키", "황토색", "탄색"},
    {"노랑", "노란색", "옐로우", "골드", "금색"},
    {"초록", "초록색", "그린", "연두", "민트", "카키"},
    {"보라", "보라색", "퍼플", "바이올렛", "라벤더"},
]


def expand_keywords(word: str, synonym_groups: list) -> set:
    """입력 단어의 공백 제거형과 유의어 그룹 전체를 반환"""
    clean = re.sub(r"\s+", "", str(word).strip().lower())
    if not clean:
        return set()
    expanded = {clean, str(word).strip().lower()}
    for group in synonym_groups:
        norm_group = {re.sub(r"\s+", "", g.lower()) for g in group}
        if any(clean in g or g in clean for g in norm_group):
            expanded.update(norm_group)
            expanded.update(g.lower() for g in group)
    return expanded


def extract_color_from_uniq(uniq_text: str) -> str:
    if not isinstance(uniq_text, str):
        return ""
    match = re.search(r"\[[^\]]+\(([^)]+)\)\]", uniq_text)
    return match.group(1) if match else uniq_text


# =====================================
# 2. 1차 정밀 규칙 기반 유사도 (동적 정규화 100점)
# =====================================

def calculate_rule_score(row, query: dict) -> float:
    earned = 0.0
    max_possible = 0.0

    prdt_nm = str(row.get("fdPrdtNm", "")).lower()
    prdt_cl = str(row.get("prdtClNm", "")).lower()
    uniq_text = str(row.get("uniq", "")).lower()
    dep_place = str(row.get("depPlace", "")).lower()
    fd_place = str(row.get("fdPlace", "")).lower()
    fd_ymd_str = str(row.get("fdYmd", "")).strip()

    # 1) 물품 종류 (가중치 45)
    q_item = query.get("item_name", "").strip()
    if q_item:
        max_possible += 45.0
        item_kws = expand_keywords(q_item, ITEM_SYNONYMS)
        target_text = re.sub(r"\s+", "", f"{prdt_nm} {prdt_cl}")
        if any(kw in target_text for kw in item_kws):
            earned += 45.0
        else:
            sim = max(
                SequenceMatcher(None, q_item.lower(), prdt_nm).ratio(),
                SequenceMatcher(None, q_item.lower(), prdt_cl).ratio(),
            )
            earned += sim * 45.0

    # 2) 색상 (가중치 25)
    q_color = query.get("color", "").strip()
    if q_color:
        max_possible += 25.0
        color_kws = expand_keywords(q_color, COLOR_SYNONYMS)
        extracted_color = extract_color_from_uniq(uniq_text)
        target_color_text = re.sub(r"\s+", "", f"{extracted_color} {prdt_nm} {uniq_text}")
        if any(kw in target_color_text for kw in color_kws):
            earned += 25.0
        else:
            earned += SequenceMatcher(None, q_color.lower(), extracted_color).ratio() * 25.0

    # 3) 장소 (가중치 20)
    q_place = query.get("place", "").strip()
    if q_place:
        max_possible += 20.0
        q_p_clean = re.sub(r"\s+", "", q_place.lower())
        target_place = re.sub(r"\s+", "", f"{dep_place} {fd_place} {uniq_text}")
        # 핵심 지명 토큰 분리 매칭 (예: '인하대학교 학생회관' -> '인하대학교'만 맞아도 높은 점수)
        tokens = [t for t in re.split(r"[\s,]+", q_place.lower()) if len(t) >= 2]
        if q_p_clean in target_place:
            earned += 20.0
        elif tokens and any(t in target_place for t in tokens):
            earned += 16.0
        else:
            sim_p = max(
                SequenceMatcher(None, q_p_clean, re.sub(r"\s+", "", dep_place)).ratio(),
                SequenceMatcher(None, q_p_clean, re.sub(r"\s+", "", fd_place)).ratio(),
            )
            earned += sim_p * 20.0

    # 4) 날짜 (가중치 10)
    q_date_str = query.get("lost_date", "").strip()
    if q_date_str and fd_ymd_str:
        try:
            q_date = datetime.strptime(q_date_str, "%Y-%m-%d")
            f_date = datetime.strptime(fd_ymd_str, "%Y-%m-%d")
            max_possible += 10.0
            diff = (f_date - q_date).days
            if 0 <= diff <= 1:
                earned += 10.0
            elif 2 <= diff <= 4:
                earned += 8.0
            elif 5 <= diff <= 10:
                earned += 5.0
            elif -2 <= diff < 0:
                earned += 4.0
        except ValueError:
            pass

    if max_possible == 0:
        return 0.0

    # 입력된 조건들만의 비율로 100점 만점 정규화
    return round((earned / max_possible) * 100.0, 1)


# =====================================
# 3. 2차 GPT-4o-mini 의미 기반 재순위화 (Re-ranking)
# =====================================

def ai_rerank_candidates(candidates_df: pd.DataFrame, query: dict) -> pd.DataFrame:
    """상위 후보들의 상세 설명(uniq)과 사용자 검색 조건을 GPT-4o-mini로 의미 비교해 점수 보정"""
    if candidates_df.empty:
        return candidates_df

    items_payload = []
    for idx, row in candidates_df.iterrows():
        items_payload.append({
            "row_id": int(idx),
            "name": str(row.get("fdPrdtNm", "")),
            "category": str(row.get("prdtClNm", "")),
            "place": str(row.get("depPlace", "")),
            "date": str(row.get("fdYmd", "")),
            "detail": str(row.get("uniq", ""))[:220],
            "rule_score": float(row.get("similarity_score", 0.0)),
        })

    prompt = f"""
    당신은 분실물 매칭 정확도를 높이는 AI 심사관입니다.
    사용자의 분실물 정보와 습득물 후보 목록을 의미적으로 비교하여 각 후보의 최종 일치율(0~100점)을 평가하세요.
    - 동의어/상하위 개념(예: 에어팟=무선이어폰, 아이스하키 장갑=장갑, 인하대=인하대학교)은 같은 물품으로 높게 평가하세요.
    - 세부 특징(features)이나 브랜드, 색상 뉘앙스가 일치하면 가산점을 주세요.
    - 물품 종류가 명백히 다르면 낮은 점수를 주세요.

    [사용자 분실 정보]
    {json.dumps(query, ensure_ascii=False)}

    [습득물 후보 목록]
    {json.dumps(items_payload, ensure_ascii=False)}

    아래 JSON 형식으로만 응답하세요:
    {{
        "scores": [
            {{"row_id": 0, "final_score": 95.5}},
            ...
        ]
    }}
    """

    try:
        response = aoai_client.chat.completions.create(
            model=DEPLOYMENT_NAME,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
        )
        result = json.loads(response.choices[0].message.content)
        score_map = {item["row_id"]: float(item["final_score"]) for item in result.get("scores", [])}

        # 기존 규칙 점수(40%) + AI 의미 점수(60%) 하이브리드 결합
        def blend_score(row):
            rid = int(row.name)
            rule_s = float(row["similarity_score"])
            ai_s = score_map.get(rid, rule_s)
            return round(rule_s * 0.4 + ai_s * 0.6, 1)

        candidates_df["similarity_score"] = candidates_df.apply(blend_score, axis=1)
    except Exception as e:
        print(f"[AI Re-ranking 건너뜀 - 기본 규칙 점수 사용]: {e}")

    return candidates_df


# =====================================
# 4. 최종 TOP 5 검색 함수
# =====================================

def search_top5_items(csv_path: str, query: dict, use_ai_rerank: bool = True) -> pd.DataFrame:
    df = pd.read_csv(csv_path)

    # 1단계: 전체 데이터(1,000건) 빠른 규칙 기반 채점
    df["similarity_score"] = df.apply(lambda row: calculate_rule_score(row, query), axis=1)

    # 상위 12개 후보 추리기
    top_candidates = df.sort_values(by="similarity_score", ascending=False).head(12).copy()

    # 2단계: 상위 12개에 대해서만 GPT-4o-mini 정밀 의미 재순위화 수행
    if use_ai_rerank:
        top_candidates = ai_rerank_candidates(top_candidates, query)

    return top_candidates.sort_values(by="similarity_score", ascending=False).head(5)


if __name__ == "__main__":
    test_query = {
        "item_name": "아이스하키 장갑",
        "color": "검정",
        "place": "목동",
        "lost_date": "2026-12-08",
        "features": "Bauer 브랜드의 검정색 아이스하키 장갑"
    }
    res = search_top5_items("data/found_items_detail.csv", test_query)
    for rank, (_, r) in enumerate(res.iterrows(), 1):
        print(f"{rank}위 ({r['similarity_score']}점) | {r['fdPrdtNm']} | {r['depPlace']} | {r['fdYmd']}")
