from enum import Enum

from pydantic import BaseModel


class PixelFormat(str, Enum):
    """Raw frame formats. The sender states the RGB565 byte order explicitly."""

    gray8 = "gray8"  # 1 byte/pixel, 0=black
    rgb565_be = "rgb565_be"  # 2 bytes/pixel, high byte first
    rgb565_le = "rgb565_le"  # 2 bytes/pixel, low byte first


BYTES_PER_PIXEL = {
    PixelFormat.gray8: 1,
    PixelFormat.rgb565_be: 2,
    PixelFormat.rgb565_le: 2,
}


class OcrLineOut(BaseModel):
    text: str
    confidence: float
    box: list[int]  # [x1, y1, x2, y2] in frame pixels


class OcrOut(BaseModel):
    lang: str  # OCR model used: "en" | "ar"
    detected_lang: str | None = None  # set when lang=auto: "en" | "ar" | "unknown"
    # ok: text is usable. no_text: nothing detected.
    # low_quality: something detected but unreliable -> ask user to recapture; `text` is empty.
    status: str
    text: str
    mean_confidence: float
    lines: list[OcrLineOut]


class EntityOut(BaseModel):
    type: str  # PRICE | TOTAL | PERCENT | DATE | EXPIRY | TIME | PHONE | QUANTITY
    text: str  # exact span from the OCR text
    value: str  # same span with ASCII digits
    line: int


class DocTypeOut(BaseModel):
    label: str  # receipt | menu | sign | medicine | product_label | document | unknown
    confidence: float


class NlpOut(BaseModel):
    doc_type: DocTypeOut
    entities: list[EntityOut]


class FrameResponse(BaseModel):
    frame_id: str
    width: int
    height: int
    pixel_format: PixelFormat
    received_bytes: int
    decoded_channels: int  # 1 for gray8, 3 (BGR) for rgb565_*
    ocr: OcrOut
    nlp: NlpOut  # VEO's own NLP on the OCR text (empty when OCR status is not ok)


class HealthResponse(BaseModel):
    status: str
    version: str
