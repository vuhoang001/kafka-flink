from fastapi import APIRouter
from pydantic import BaseModel

from . import data

router = APIRouter(prefix="/api/v1/m15", tags=["M15 · AI Chatbot & Voice"])


class ChatRequest(BaseModel):
    message: str


@router.get("/suggestions")
def suggestions():
    """Câu hỏi gợi ý cho BGĐ."""
    return data.SUGGESTIONS


@router.post("/chat")
def chat(req: ChatRequest):
    """Chatbot rule-based mô phỏng AI Assistant (demo)."""
    q = req.message.lower()
    for keyword, answer in data.CHAT_MAP.items():
        if keyword in q:
            return {"question": req.message, "answer": answer}
    return {"question": req.message, "answer": data.FALLBACK}


@router.get("/clinical-features")
def clinical_features():
    """Tính năng Clinical AI cho bác sĩ."""
    return {"features": data.CLINICAL_FEATURES, "voice_notes_today": 284,
            "time_saved_hours_month": 480}


@router.get("/patient-chatbot")
def patient_chatbot():
    """Thống kê Patient Chatbot (Zalo/App/Web)."""
    return data.PATIENT_CHATBOT_STATS
