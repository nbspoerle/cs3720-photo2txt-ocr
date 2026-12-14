"""Mini Project 3 - Part 1: Receipt OCR backend (FastAPI + Tesseract).

Run locally:   uvicorn server:app --host 0.0.0.0 --port 8000
Swagger UI:    http://localhost:8000/docs   ->  POST /ocr

The two "computer vision improvements" from the assignment are controlled by
OCR_IMPROVED so you can take the before/after screenshots without editing code:
    OCR_IMPROVED=0  (default) -> original instructions
    OCR_IMPROVED=1            -> Improve 1 (--psm 6) + Improve 2 (grayscale + autocontrast)
On Render, set it under Environment -> Environment Variables, then redeploy.
"""

import io
import os

import pytesseract
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from PIL import Image, ImageOps, UnidentifiedImageError

load_dotenv()

OCR_IMPROVED = os.getenv("OCR_IMPROVED", "0").strip().lower() in ("1", "true", "yes")

# On Windows, point pytesseract at tesseract.exe if it is not on PATH.
TESSERACT_CMD = os.getenv("TESSERACT_CMD")
if TESSERACT_CMD:
    pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD

app = FastAPI(title="Photo2Txt - Receipt OCR")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"status": "ok", "endpoint": "POST /ocr", "improved": OCR_IMPROVED}


@app.post("/ocr")
def read_photo(photo: UploadFile = File(...)):
    data = photo.file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty upload")

    try:
        photo = Image.open(io.BytesIO(data))
        photo = ImageOps.exif_transpose(photo)  # phone photos carry rotation in EXIF
    except UnidentifiedImageError:
        raise HTTPException(status_code=400, detail="File is not a valid image")

    try:
        if OCR_IMPROVED:
            # IMPROVE 2 - grayscale + autocontrast to reduce shadows
            photo = ImageOps.autocontrast(photo.convert("L"))
            # IMPROVE 1 - treat the receipt as one uniform block so prices stay on their line
            text = pytesseract.image_to_string(photo, lang="eng", config="--psm 6", timeout=15)
        else:
            # Original instructions (before improvements)
            photo = photo.convert("RGB")
            text = pytesseract.image_to_string(photo, lang="eng", timeout=15)
    except RuntimeError:
        raise HTTPException(status_code=504, detail="OCR timed out")
    except pytesseract.TesseractNotFoundError:
        raise HTTPException(status_code=500, detail="Tesseract is not installed on the server")

    return {"text": text.strip()}
