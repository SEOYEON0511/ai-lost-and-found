import os
import json
from dotenv import load_dotenv
from azure.core.credentials import AzureKeyCredential
from azure.ai.documentintelligence import DocumentIntelligenceClient
from openai import AzureOpenAI

load_dotenv()
 
DOC_ENDPOINT = os.getenv("AZURE_DOC_ENDPOINT") or os.getenv("AZURE_OPENAI_ENDPOINT")
DOC_KEY = os.getenv("AZURE_DOC_KEY") or os.getenv("AZURE_OPENAI_API_KEY")

# 1. Document Intelligence 클라이언트 초기화
doc_client = DocumentIntelligenceClient(
    endpoint=DOC_ENDPOINT,
    credential=AzureKeyCredential(DOC_KEY),
)

# 2. 추출된 문서 텍스트를 JSON 조건으로 구조화할 Azure OpenAI 클라이언트
aoai_client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
)
DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini")


def analyze_lost_report_document(file_path: str) -> dict:
    """
    분실물 신고서(이미지 또는 PDF)에서 텍스트를 추출하고
    matcher.py에 전달할 검색 조건 딕셔너리를 반환합니다.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"신고서 파일을 찾을 수 없습니다: {file_path}")

    # 1) Azure Document Intelligence OCR 실행
    with open(file_path, "rb") as f:
        poller = doc_client.begin_analyze_document(
            model_id="prebuilt-layout",
            body=f,
            content_type="application/octet-stream",
        )
    result = poller.result()
    extracted_text = result.content or ""
    print(f"[Document Intelligence 추출 텍스트]:\n{extracted_text[:300]}...\n")

    if not extracted_text.strip():
        return {"item_name": "", "color": "", "place": "", "lost_date": "", "raw_text": ""}

    # 2) 추출된 신고서 텍스트 -> 검색 조건 JSON 변환
    prompt = f"""
    아래는 분실물 신고서 문서에서 추출한 텍스트입니다.
    이 문서에서 분실물 검색에 필요한 핵심 정보를 추출하여 JSON 형식으로만 응답하세요.
    문서에 없는 항목은 빈 문자열("")로 두세요.

    [신고서 텍스트]
    {extracted_text}

    {{
        "item_name": "분실 물품명 (예: 카드 지갑, 장갑, 모자, 백팩 등)",
        "color": "대표 색상 한 단어 (예: 검정, 흰색, 회색, 파랑, 빨강, 갈색 등)",
        "place": "분실 장소 (예: 인하대학교, 목동실내빙상장 등)",
        "lost_date": "분실 일자 (YYYY-MM-DD 형식)"
    }}
    """

    response = aoai_client.chat.completions.create(
        model=DEPLOYMENT_NAME,
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1,
    )

    parsed = json.loads(response.choices[0].message.content)
    parsed["raw_text"] = extracted_text
    return parsed


# =====================================
# 테스트 실행
# =====================================
if __name__ == "__main__":
    from matcher import search_top5_items

    # 테스트용 분실물 신고서 이미지나 PDF 경로 (없으면 메모장에 손글씨/타이핑 후 캡처한 이미지도 가능)
    sample_doc = "images\\lost_report 1.png"
    if os.path.exists(sample_doc):
        query = analyze_lost_report_document(sample_doc)
        print("=== [신고서 분석 결과] ===")
        print(json.dumps({k: v for k, v in query.items() if k != "raw_text"}, ensure_ascii=False, indent=2))

        top5 = search_top5_items("data/found_items_detail.csv", query)
        print("\n=== [매칭 TOP 5] ===")
        for rank, (_, item) in enumerate(top5.iterrows(), start=1):
            print(f"{rank}위 ({item['similarity_score']}점) | {item['fdPrdtNm']} | {item['depPlace']}")
    else:
        print(f"테스트하려면 '{sample_doc}' 경로에 신고서 이미지(.jpg/.png)나 PDF를 넣어주세요.")
