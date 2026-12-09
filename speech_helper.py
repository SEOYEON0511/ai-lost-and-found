import os
import json
from datetime import datetime
from dotenv import load_dotenv
import azure.cognitiveservices.speech as speechsdk
from openai import AzureOpenAI

load_dotenv()
 
SPEECH_KEY = os.getenv("AZURE_SPEECH_KEY")
SPEECH_REGION = os.getenv("AZURE_SPEECH_REGION", "koreacentral")

# 자연어 음성 문장에서 검색 조건(물품, 색상, 장소, 날짜)을 뽑기 위한 Azure OpenAI 클라이언트
aoai_client = AzureOpenAI(
    api_key=os.getenv("AZURE_OPENAI_API_KEY"),
    api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-12-01-preview"),
    azure_endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
)
DEPLOYMENT_NAME = os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini")


# =====================================
# 1. STT: 음성 -> 텍스트 변환 (마이크 또는 오디오 파일)
# =====================================

def speech_to_text(audio_path: str = None) -> str:
    """
    audio_path가 주어지면 해당 오디오 파일(.wav)을 인식하고,
    None이면 기본 마이크로 음성을 인식하여 한국어 텍스트로 반환합니다.
    """
    speech_config = speechsdk.SpeechConfig(
        subscription=SPEECH_KEY,
        region=SPEECH_REGION
    )
    speech_config.speech_recognition_language = "ko-KR"

    if audio_path:
        audio_config = speechsdk.audio.AudioConfig(filename=audio_path)
    else:
        print("🎤 말씀해 주세요... (예: 어제 인하대학교에서 검정색 카드 지갑을 잃어버렸어요)")
        audio_config = speechsdk.audio.AudioConfig(use_default_microphone=True)

    recognizer = speechsdk.SpeechRecognizer(
        speech_config=speech_config,
        audio_config=audio_config
    )

    result = recognizer.recognize_once_async().get()

    if result.reason == speechsdk.ResultReason.RecognizedSpeech:
        print(f"[STT 인식 결과]: {result.text}")
        return result.text
    elif result.reason == speechsdk.ResultReason.NoMatch:
        print("[STT 경고]: 음성을 인식하지 못했습니다.")
        return ""
    elif result.reason == speechsdk.ResultReason.Canceled:
        cancellation = result.cancellation_details
        print(f"[STT 취소/에러]: {cancellation.reason} - {cancellation.error_details}")
        return ""
    return ""


# =====================================
# 2. 인식된 텍스트 -> 검색 조건(JSON) 구조화
# =====================================

def parse_speech_to_query(spoken_text: str) -> dict:
    """음성 인식 텍스트에서 matcher.py용 검색 딕셔너리 추출"""
    if not spoken_text.strip():
        return {}

    today_str = datetime.now().strftime("%Y-%m-%d")

    prompt = f"""
    오늘은 {today_str}입니다.
    사용자가 분실물 찾기 AI에게 말한 아래 문장에서 검색 조건을 추출해 JSON으로만 응답하세요.
    언급되지 않은 항목은 빈 문자열("")로 두세요.

    사용자 발화: "{spoken_text}"

    {{
        "item_name": "물품명 (예: 카드 지갑, 장갑, 모자, 백팩 등)",
        "color": "대표 색상 한 단어 (예: 검정, 흰색, 회색, 파랑, 빨강, 갈색 등)",
        "place": "분실 장소 (예: 인하대학교, 목동실내빙상장, 북항친수공원 등)",
        "lost_date": "YYYY-MM-DD 형식의 날짜 ('어제', '오늘' 등은 오늘 날짜 기준으로 계산)"
    }}
    """

    response = aoai_client.chat.completions.create(
        model=DEPLOYMENT_NAME,
        response_format={"type": "json_object"},
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1,
    )
    return json.loads(response.choices[0].message.content)


# =====================================
# 3. TTS: 검색 결과 텍스트 -> 음성 안내 (스피커 출력 + 파일 저장)
# =====================================

def text_to_speech(text: str, output_wav: str = "data/tts_result.wav") -> str:
    """텍스트를 한국어 음성으로 변환하여 스피커로 재생하고 파일로 저장합니다."""
    speech_config = speechsdk.SpeechConfig(
        subscription=SPEECH_KEY,
        region=SPEECH_REGION
    )
    # 한국어 자연스러운 여성 음성 (선희: ko-KR-SunHiNeural / 남성: ko-KR-InJoonNeural)
    speech_config.speech_synthesis_voice_name = "ko-KR-SunHiNeural"

    os.makedirs(os.path.dirname(output_wav), exist_ok=True)
    audio_config = speechsdk.audio.AudioOutputConfig(filename=output_wav)

    synthesizer = speechsdk.SpeechSynthesizer(
        speech_config=speech_config,
        audio_config=audio_config
    )

    result = synthesizer.speak_text_async(text).get()

    if result.reason == speechsdk.ResultReason.SynthesizingAudioCompleted:
        print(f"[TTS 생성 완료]: {output_wav}")
        return output_wav
    else:
        print(f"[TTS 에러]: {result.cancellation_details.error_details}")
        return ""


# =====================================
# 4. 테스트 실행 (마이크 STT -> 조건 추출 -> 매칭 -> TTS 생성)
# =====================================

if __name__ == "__main__":
    from matcher import search_top5_items

    # 1) 마이크 입력 테스트 (마이크가 없으면 text 변수에 직접 문장을 넣어 테스트 가능)
    recognized_text = speech_to_text()

    if recognized_text:
        # 2) 발화 내용에서 검색 조건 추출
        query = parse_speech_to_query(recognized_text)
        print("\n[추출된 검색 조건]:", query)

        # 3) TOP 5 매칭 수행
        top5 = search_top5_items("data/found_items_detail.csv", query)
        if not top5.empty:
            best = top5.iloc[0]
            guide_msg = (
                f"분실물 검색 결과 총 {len(top5)}건의 후보를 찾았습니다. "
                f"가장 유사한 물품은 유사도 {best['similarity_score']}점의 "
                f"{best['fdPrdtNm']}이며, 현재 {best['depPlace']}에 보관 중입니다."
            )
            print("\n[TTS 안내 문구]:", guide_msg)
            text_to_speech(guide_msg)
