from typing import Literal

from pydantic import BaseModel, Field

from app.services.ai_service import Task


class AskRequest(BaseModel):
    task: Task
    question: str | None = Field(default=None, max_length=500)  # required for task=ask
    answer_lang: Literal["en", "ar"] = "en"  # ignored for read/translate
    frame_id: str | None = None  # if set, must still be the last capture


class AskResponse(BaseModel):
    frame_id: str
    task: Task
    # What OCR read, kept separate from the interpretation.
    ocr_status: str
    ocr_text: str
    # The answer to speak. source: "ocr" = text as read, "table" = exact calculation from a
    # verified receipt table, "extractive" = exact quote found offline when the LLM is
    # unavailable, "mt" = VEO's own EN->Egyptian translator, "ai" = model, "system" = fixed message.
    answer: str
    answer_lang: str
    source: Literal["ocr", "table", "extractive", "mt", "ai", "system"]
    answered: bool  # false: not in the text, unclear, or unusable capture
    needs_recapture: bool  # true only when the picture itself is the problem
    sensitive: bool  # medical/legal/financial: not professional advice
    unverified_numbers: list[str]  # numbers in the answer not found in the OCR text
    model: str | None
    doc_type: str = "unknown"  # VEO's document-type classifier on the capture
    # VEO's hallucination check (AI answers only): supported, score, unsupported_sentences,
    # cross_lingual (check is less reliable then), model. None when not checked.
    faithfulness: dict | None = None
    # GET this for the answer as speech (PCM WAV). Fetch again to repeat.
    answer_id: str
    audio_url: str


class CommandRequest(BaseModel):
    text: str = Field(max_length=500)  # what the user said or typed
    answer_lang: Literal["en", "ar"] | None = None  # default: the language the user used


class IntentScore(BaseModel):
    intent: str
    p: float


class CommandResponse(BaseModel):
    # VEO's NLP analysis of the utterance
    text_lang: str  # "en" | "ar" | "unknown" (Arabizi counts as "ar")
    arabizi: bool
    intent: str  # capture|read|explain|summarize|translate|question|repeat|stop|out_of_scope|unclear
    confidence: float
    top: list[IntentScore]
    answer_lang: str
    # What the device/app should do now:
    #   capture      take a new picture and POST /frames
    #   answer       `answer` holds the result (play audio_url)
    #   repeat       replay audio_url (the last answer)
    #   stop         stop playback
    #   need_capture no picture yet: play the message
    #   clarify      not sure what was meant: play the message
    #   out_of_scope not a VEO task (alarm, weather, ...): play the message
    action: Literal["capture", "answer", "repeat", "stop", "need_capture", "clarify", "out_of_scope"]
    message: str | None = None
    audio_url: str | None = None
    answer: AskResponse | None = None
