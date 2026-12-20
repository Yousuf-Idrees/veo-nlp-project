"""/api/v1 routes."""

import logging
import uuid
from functools import lru_cache
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.concurrency import run_in_threadpool

from app.core.config import Settings, get_settings
from app.core.errors import ApiError
from app.nlp import doctype, extract, faithfulness, intent, lang_id
from app.schemas.ask import AskRequest, AskResponse, CommandRequest, CommandResponse, IntentScore
from app.schemas.frame import (
    DocTypeOut,
    EntityOut,
    FrameResponse,
    HealthResponse,
    NlpOut,
    OcrLineOut,
    OcrOut,
    PixelFormat,
)
from app.services import ai_service
from app.services.ai_service import (
    AiBadResponse,
    AiProvider,
    AiQuotaExceeded,
    AiUnavailable,
    Task,
)
from app.services.conversation_service import CaptureContext, ConversationStore
from app.services.image_processing import decode_frame, validate_frame
from app.services.ocr_service import OcrLang, OcrService
from app.services.tts_service import CHANNELS, SAMPLE_RATES, TtsService, TtsUnavailable

VERSION = "0.1.0"
log = logging.getLogger("veo.api")
router = APIRouter(prefix="/api/v1")


@lru_cache
def get_ocr_service() -> OcrService:
    return OcrService()


@lru_cache
def get_conversation_store() -> ConversationStore:
    s = get_settings()
    return ConversationStore(ttl_s=s.context_ttl_s, max_turns=s.context_max_turns)


@lru_cache
def get_ai_provider() -> AiProvider | None:
    """Claude first (if ANTHROPIC_API_KEY is set), Gemini as backup (if AI_API_KEY is set).
    None when neither key is set; tasks that need the model then return 503."""
    s = get_settings()
    providers = []
    if s.anthropic_api_key is not None and s.anthropic_api_key.get_secret_value():
        from app.services.anthropic_provider import AnthropicProvider

        providers.append(
            AnthropicProvider(
                s.anthropic_api_key.get_secret_value(), s.anthropic_model, s.ai_timeout_s,
                s.anthropic_effort,
            )
        )
    if s.ai_api_key is not None and s.ai_api_key.get_secret_value():
        from app.services.gemini_provider import GeminiProvider

        models = [m.strip() for m in s.ai_models.split(",") if m.strip()]
        providers.append(GeminiProvider(s.ai_api_key.get_secret_value(), models, s.ai_timeout_s))
    if not providers:
        return None
    if len(providers) == 1:
        return providers[0]
    from app.services.anthropic_provider import FallbackProvider

    return FallbackProvider(providers)


@lru_cache
def get_tts_service() -> TtsService:
    s = get_settings()
    online = {lang: voice for lang, engine, voice in (
        ("en", s.tts_en_engine, s.tts_en_edge_voice), ("ar", s.tts_ar_engine, s.tts_ar_edge_voice),
    ) if engine == "edge"}
    return TtsService(
        s.tts_voice_dir, {"en": s.tts_voice_en, "ar": s.tts_voice_ar}, s.tts_max_chars,
        online=online, online_timeout_s=s.tts_online_timeout_s,
    )


def get_faith_check():
    """Hallucination checker (multilingual NLI + number check). Overridable in tests."""
    return faithfulness.check


@lru_cache
def get_translator():
    """VEO's own EN->Egyptian model, or None when MT_MODEL_DIR isn't set."""
    s = get_settings()
    source = s.mt_model_dir or s.mt_model_id
    if not source:
        return None
    from app.services.mt_service import Translator

    return Translator(source)


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok", version=VERSION)


async def _read_body_capped(request: Request, limit: int) -> bytes:
    """Read the body, rejecting early if it exceeds `limit` (checks header and stream)."""
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise ApiError(413, "payload_too_large", f"body exceeds {limit} bytes")
    buf = bytearray()
    async for chunk in request.stream():
        buf.extend(chunk)
        if len(buf) > limit:
            raise ApiError(413, "payload_too_large", f"body exceeds {limit} bytes")
    return bytes(buf)


@router.post("/frames", response_model=FrameResponse)
async def upload_frame(
    request: Request,
    width: Annotated[int, Query(description="Frame width in pixels")],
    height: Annotated[int, Query(description="Frame height in pixels")],
    format: Annotated[PixelFormat, Query(description="Raw pixel format")],
    settings: Annotated[Settings, Depends(get_settings)],
    ocr_service: Annotated[OcrService, Depends(get_ocr_service)],
    store: Annotated[ConversationStore, Depends(get_conversation_store)],
    lang: Annotated[
        Literal["auto", "en", "ar"],
        Query(description="Text language; 'auto' = detect with VEO's language ID"),
    ] = "auto",
) -> FrameResponse:
    """Accept one raw frame (application/octet-stream), decode, OCR. Held in memory only."""
    data = await _read_body_capped(request, settings.max_frame_bytes)
    validate_frame(
        data, width, height, format, settings.max_frame_width, settings.max_frame_height
    )
    image = decode_frame(data, width, height, format)

    frame_id = uuid.uuid4().hex
    try:
        if lang == "auto":
            result = await run_in_threadpool(ocr_service.read_auto, image)
        else:
            result = await run_in_threadpool(ocr_service.read, image, OcrLang(lang))
    except Exception:
        log.exception("frame %s OCR failed", frame_id)
        raise ApiError(500, "ocr_failed", "OCR engine error; frame was decoded but not read")

    # This capture becomes the conversation context; the previous one is dropped.
    # Unknown language (e.g. no text): fall back to English for messages/voice.
    used_lang = result.lang if result.lang in ("en", "ar") else "en"
    # VEO's NLP on usable text only (never on low-quality guesses).
    if result.status.value == "ok":
        dt = await run_in_threadpool(doctype.classify, result.text)
        ents = extract.extract(result.text)
    else:
        dt, ents = doctype.DocType("unknown", 0.0), []
    store.set_capture(frame_id, used_lang, result.status.value, result.text, dt.label)

    # Metadata only: never log pixel data or recognized text.
    log.info(
        "frame %s %dx%d %s ocr=%s lines=%d doc=%s entities=%d",
        frame_id, width, height, format.value, result.status.value, len(result.lines),
        dt.label, len(ents),
    )
    return FrameResponse(
        ocr=OcrOut(
            lang=used_lang,
            detected_lang=result.detected_lang or None,
            status=result.status.value,
            text=result.text,
            mean_confidence=result.mean_confidence,
            lines=[OcrLineOut(**vars(ln)) for ln in result.lines],
        ),
        nlp=NlpOut(
            doc_type=DocTypeOut(label=dt.label, confidence=dt.confidence),
            entities=[EntityOut(**vars(e)) for e in ents],
        ),
        frame_id=frame_id,
        width=width,
        height=height,
        pixel_format=format,
        received_bytes=len(data),
        decoded_channels=1 if image.ndim == 2 else image.shape[2],
    )


async def _run_ask(
    ctx: CaptureContext,
    task: Task,
    question: str | None,
    answer_lang: str,
    store: ConversationStore,
    provider: AiProvider | None,
    faith_check,
) -> AskResponse:
    """Shared by /ask and /command: answer about the last capture, map errors, store the answer."""
    try:
        result = await run_in_threadpool(
            ai_service.answer, ctx, task, question, answer_lang, provider, faith_check,
            get_translator(),
        )
    except AiQuotaExceeded as e:
        log.warning("ask %s %s: AI quota exceeded: %s", ctx.frame_id, task.value, e)
        raise ApiError(429, "ai_quota_exceeded", "AI usage limit reached; try later")
    except AiUnavailable as e:
        log.warning("ask %s %s: AI unavailable: %s", ctx.frame_id, task.value, e)
        if provider is None:
            raise ApiError(503, "ai_not_configured", "AI_API_KEY is not set on the backend")
        raise ApiError(502, "ai_unavailable", "AI service unavailable right now; try again")
    except AiBadResponse as e:
        log.warning("ask %s %s: bad AI reply: %s", ctx.frame_id, task.value, e)
        raise ApiError(502, "ai_bad_response", "AI reply was malformed; try again")

    if result.source == "ai":
        store.add_turn(ctx.frame_id, f"{task.value}: {question or ''}".rstrip(": "), result.answer)
    answer_id = uuid.uuid4().hex
    store.set_last_answer(ctx.frame_id, answer_id, result.answer, result.answer_lang)
    # Metadata only: never log questions, OCR text, or answers.
    log.info(
        "ask %s task=%s source=%s recapture=%s model=%s",
        ctx.frame_id, task.value, result.source, result.needs_recapture, result.model,
    )
    return AskResponse(
        frame_id=ctx.frame_id,
        task=task,
        ocr_status=ctx.ocr_status,
        ocr_text=ctx.ocr_text,
        answer=result.answer,
        answer_lang=result.answer_lang,
        source=result.source,
        answered=result.answered,
        needs_recapture=result.needs_recapture,
        sensitive=result.sensitive,
        unverified_numbers=result.unverified_numbers,
        model=result.model,
        doc_type=ctx.doc_type,
        faithfulness=result.faithfulness,
        answer_id=answer_id,
        audio_url=f"/api/v1/audio/{answer_id}",
    )


@router.post("/ask", response_model=AskResponse)
async def ask(
    req: AskRequest,
    store: Annotated[ConversationStore, Depends(get_conversation_store)],
    provider: Annotated[AiProvider | None, Depends(get_ai_provider)],
    faith_check: Annotated[object, Depends(get_faith_check)],
) -> AskResponse:
    """Read / explain / summarize / translate / answer a question about the LAST capture."""
    ctx = store.get()
    if ctx is None:
        raise ApiError(409, "no_capture", "no recent capture; take a picture first")
    if req.frame_id and req.frame_id != ctx.frame_id:
        raise ApiError(409, "capture_expired", "that capture was replaced or expired; recapture")
    question = (req.question or "").strip()
    if req.task is Task.ask and not question:
        raise ApiError(422, "missing_question", "task=ask needs a question")
    return await _run_ask(
        ctx, req.task, question or None, req.answer_lang, store, provider, faith_check
    )


INTENT_TASK = {
    "read": Task.read,
    "explain": Task.explain,
    "summarize": Task.summarize,
    "translate": Task.translate,
    "question": Task.ask,
}


@router.post("/command", response_model=CommandResponse)
async def command(
    req: CommandRequest,
    store: Annotated[ConversationStore, Depends(get_conversation_store)],
    provider: Annotated[AiProvider | None, Depends(get_ai_provider)],
    faith_check: Annotated[object, Depends(get_faith_check)],
) -> CommandResponse:
    """Free speech/text -> language ID + intent -> action. VEO's own NLP decides what to do."""
    text = req.text.strip()
    if not text:
        raise ApiError(422, "missing_text", "say or type something")
    lang_res = await run_in_threadpool(lang_id.detect, text)
    intent_res = await run_in_threadpool(intent.classify, text)
    # Answer in the language the user spoke (Arabizi -> Arabic) unless the client fixes it.
    lang = req.answer_lang or (lang_res.lang if lang_res.lang in ("en", "ar") else "en")
    out = CommandResponse(
        text_lang=lang_res.lang,
        arabizi=lang_res.arabizi,
        intent=intent_res.intent,
        confidence=intent_res.confidence,
        top=[IntentScore(intent=k, p=v) for k, v in intent_res.top],
        answer_lang=lang,
        action="clarify",
    )
    ctx = store.get()

    def say(key: str) -> None:
        out.message = MESSAGES[key][lang]
        answer_id = uuid.uuid4().hex
        store.set_message(answer_id, out.message, lang)
        out.audio_url = f"/api/v1/audio/{answer_id}"

    if intent_res.intent == "capture":
        out.action = "capture"  # the device/app takes a picture, then POSTs /frames
    elif intent_res.intent == "stop":
        out.action = "stop"
    elif intent_res.intent == "repeat":
        last = ctx.last_answer if ctx else None
        if last:
            out.action = "repeat"
            out.audio_url = f"/api/v1/audio/{last[0]}"
        else:
            out.action = "clarify"
            say("nothing_to_repeat")
    elif intent_res.intent in INTENT_TASK:
        if ctx is None:
            out.action = "need_capture"
            say("need_capture")
        else:
            out.action = "answer"
            task = INTENT_TASK[intent_res.intent]
            out.answer = await _run_ask(
                ctx, task, text if task is Task.ask else None, lang, store, provider, faith_check
            )
            out.audio_url = out.answer.audio_url
    elif intent_res.intent == "out_of_scope":  # e.g. "set an alarm", "what's the weather"
        out.action = "out_of_scope"
        say("out_of_scope")
    else:  # "unclear": ask, don't guess
        say("clarify")
    log.info(
        "command intent=%s conf=%.2f lang=%s action=%s",
        out.intent, out.confidence, lang_res.lang, out.action,
    )
    return out


MESSAGES = {
    "clarify": {
        "en": "Sorry, I didn't get that. Say 'read this' for a new picture, or ask about the last one.",
        "ar": "لم أفهم. قل «اقرأ ده» أو اسأل عن الصورة.",
    },
    "need_capture": {
        "en": "There's no recent picture. Point at the text and say 'read this'.",
        "ar": "لا توجد صورة حديثة. وجّه الكاميرا إلى النص وقل «اقرأ هذا».",
    },
    "out_of_scope": {
        "en": "I can only help with text in front of you: reading, explaining, translating, or questions about it.",
        "ar": "أستطيع المساعدة فقط في النص الذي أمامك: قراءته أو شرحه أو ترجمته أو الإجابة عن أسئلة حوله.",
    },
    "nothing_to_repeat": {
        "en": "There's nothing to repeat yet.",
        "ar": "لا يوجد شيء لإعادته بعد.",
    },
}


@router.get(
    "/audio/{answer_id}",
    response_class=Response,
    responses={200: {"content": {"audio/wav": {}}, "description": "16-bit PCM WAV"}},
)
async def answer_audio(
    answer_id: str,
    store: Annotated[ConversationStore, Depends(get_conversation_store)],
    tts: Annotated[TtsService, Depends(get_tts_service)],
    sample_rate: Annotated[int, Query(description=f"one of {SAMPLE_RATES}")] = 16000,
    channels: Annotated[int, Query(description="1 = mono, 2 = stereo (duplicated)")] = 1,
) -> Response:
    """The last answer as speech. Built in memory on each request (repeat = fetch again)."""
    if sample_rate not in SAMPLE_RATES or channels not in CHANNELS:
        raise ApiError(
            422, "invalid_audio_format", f"sample_rate in {SAMPLE_RATES}, channels in {CHANNELS}"
        )
    found = store.get_answer(answer_id)
    if found is None:
        raise ApiError(404, "audio_not_found", "not the latest answer, or it expired")
    text, lang = found
    try:
        wav = await run_in_threadpool(tts.wav, text, lang, sample_rate, channels)
    except TtsUnavailable as e:
        log.error("tts unavailable: %s", e)
        raise ApiError(503, "tts_not_ready", "speech voices not installed; see README")
    except ValueError as e:
        raise ApiError(422, "tts_bad_text", str(e))
    log.info("audio %s lang=%s %dHz %dch bytes=%d", answer_id, lang, sample_rate, channels, len(wav))
    return Response(content=wav, media_type="audio/wav")
