import os
import json
import base64
from dotenv import load_dotenv
from ultralytics import YOLO
from openai import AzureOpenAI
 
load_dotenv()

# 1. YOLO 모델 로드
yolo_model = YOLO("yolov8n.pt")

# 2. Azure OpenAI 클라이언트 초기화
client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-08-01-preview"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
)

DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini")


def encode_image_to_base64(image_path: str) -> str:
    with open(image_path, "rb") as img_file:
        return base64.b64encode(img_file.read()).decode("utf-8")


def analyze_lost_item_image(image_path: str) -> dict:
    """
    1) YOLO로 객체 탐지
    2) Azure OpenAI (gpt-4o-mini)로 한국어 물품명, 대표 색상, 세부 특징 추출
    """
    if not os.path.exists(image_path):
        raise FileNotFoundError(f"이미지 파일을 찾을 수 없습니다: {image_path}")

    # 1. YOLO 객체 탐지
    results = yolo_model(image_path, verbose=False)
    detected_objects = []
    for r in results:
        for box in r.boxes:
            cls_id = int(box.cls[0])
            label = yolo_model.names[cls_id]
            conf = float(box.conf[0])
            if conf >= 0.3:
                detected_objects.append(f"{label}({conf:.2f})")

    yolo_hint = ", ".join(detected_objects) if detected_objects else "탐지된 객체 없음"
    print(f"[YOLO 탐지 결과]: {yolo_hint}")

    # 2. Azure OpenAI (gpt-4o-mini)로 색상 및 세부 특징 정밀 분석
    base64_image = encode_image_to_base64(image_path)

    prompt = f"""
    당신은 분실물 찾기 AI의 이미지 분석 전문가입니다.
    첨부된 사진 속 분실물(주요 물건)을 분석하여 아래 JSON 형식으로만 응답하세요.
    (참고용 YOLO 탐지 힌트: {yolo_hint})

    {{
        "item_name": "한국어 물품명 (예: 카드 지갑, 백팩, 무선 이어폰, 모자, 스마트폰, 장갑 등 간결하게)",
        "color": "대표 색상 한 단어 (예: 검정, 흰색, 회색, 파랑, 빨강, 갈색, 노랑, 초록 중 택1)",
        "features": "브랜드, 재질, 무늬, 로고 등 눈에 띄는 세부 특징 1~2문장"
    }}
    """

    response = client.chat.completions.create(
        model=DEPLOYMENT_NAME,  # Azure에서는 배포 이름(Deployment Name)이 들어감
        response_format={"type": "json_object"},
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/jpeg;base64,{base64_image}"
                        },
                    },
                ],
            }
        ],
        temperature=0.2,
    )

    analysis_result = json.loads(response.choices[0].message.content)
    analysis_result["yolo_detected"] = detected_objects
    return analysis_result


# =====================================
# 테스트 실행
# =====================================
if __name__ == "__main__":
    sample_img = "images\\sample 1.jpg"
    if os.path.exists(sample_img):
        info = analyze_lost_item_image(sample_img)
        print("\n=== [Azure OpenAI 이미지 분석 결과] ===")
        print(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        print(f"테스트하려면 '{sample_img}' 경로에 이미지를 넣어주세요.")
