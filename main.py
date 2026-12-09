import os
import requests
import pandas as pd
import xml.etree.ElementTree as ET
from dotenv import load_dotenv
 
load_dotenv()
API_KEY = os.getenv("POLICE_API_KEY")

if not API_KEY:
    raise ValueError("API 인증키를 확인해 주세요.")

BASE_URL = "https://apis.data.go.kr/1320000/LosPtfundInfoInqireService"
OP_LIST = "/getPtLosfundInfoAccToClAreaPd"


def collect_max_10000_fast():
    """목록 API 10회 호출만으로 최대 10,000건을 약 10초 만에 수집"""
    list_url = BASE_URL + OP_LIST
    all_dfs = []

    print("--- [10,000건 초고속 대량 수집 시작] ---")
    for page in range(1, 11):  # 1 ~ 10페이지 (1,000건 * 10 = 10,000건)
        params = {
            "serviceKey": API_KEY,
            "START_YMD": "20260101",  # 2026년 1월 1일부터 오늘까지 전체 조회
            "END_YMD": "20261209",
            "pageNo": str(page),
            "numOfRows": "1000"
        }

        res = requests.get(list_url, params=params, timeout=30)
        res.raise_for_status()
        root = ET.fromstring(res.content)

        # API 응답 상태 확인
        result_code = root.findtext(".//resultCode")
        if result_code != "00":
            result_msg = root.findtext(".//resultMsg")
            print(f"⚠️ {page}페이지 API 경고 ({result_code}): {result_msg}")
            break

        total_count = root.findtext(".//totalCount")
        items = root.findall(".//item")

        if not items:
            print(f"{page}페이지: 더 이상 데이터가 없습니다.")
            break

        data = [{child.tag: child.text for child in item} for item in items]
        all_dfs.append(pd.DataFrame(data))
        current_sum = sum(len(d) for d in all_dfs)
        print(f"✅ {page}/10 페이지 완료 | 누적 {current_sum:,}건 (서버 전체 데이터: {total_count}건)")

    if not all_dfs:
        print("수집된 데이터가 없습니다.")
        return

    # 중복 제거 및 하나로 합치기
    df_total = pd.concat(all_dfs, ignore_index=True)
    if "atcId" in df_total.columns:
        df_total = df_total.drop_duplicates(subset=["atcId"])

    # matcher.py 및 app.py와 100% 호환되도록 누락된 상세 컬럼 기본값 보완
    expected_cols = {
        "fdPrdtNm": "물품명 미상",
        "prdtClNm": "",
        "depPlace": "보관장소 미상",
        "fdPlace": "",
        "fdYmd": "",
        "fdFilePathImg": "https://minwon24.police.go.kr/images/sub/img02_no_img.gif",
        "tel": "기관 문의 (포털 참조)",
        "atcId": "-",
        "uniq": ""
    }
    for col, default_val in expected_cols.items():
        if col not in df_total.columns:
            df_total[col] = default_val
        else:
            df_total[col] = df_total[col].fillna(default_val)

    # uniq(상세내용)가 비어있는 행에는 물품명·분류·보관장소 조합 텍스트를 채워 검색 정확도 유지
    empty_uniq_mask = df_total["uniq"].astype(str).str.strip() == ""
    df_total.loc[empty_uniq_mask, "uniq"] = (
        df_total.loc[empty_uniq_mask, "depPlace"].astype(str) + " 보관 | " +
        df_total.loc[empty_uniq_mask, "prdtClNm"].astype(str) + " - " +
        df_total.loc[empty_uniq_mask, "fdPrdtNm"].astype(str)
    )

    os.makedirs("data", exist_ok=True)
    save_path = "data/found_items_detail.csv"
    df_total.to_csv(save_path, index=False, encoding="utf-8-sig")

    print(f"\n🎉 최대 표본 저장 완료: {save_path} (총 {len(df_total):,}건)")
    print("포함된 컬럼:", df_total.columns.tolist())


if __name__ == "__main__":
    collect_max_10000_fast()
