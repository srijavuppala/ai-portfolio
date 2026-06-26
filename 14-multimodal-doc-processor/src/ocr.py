"""OCR layer: Tesseract primary, GPT-4o vision fallback."""
import os, base64
from pathlib import Path
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

def extract_from_text_file(path: str) -> str:
    """For text files (demo without Tesseract)."""
    return Path(path).read_text()

def extract_from_image(path: str) -> str:
    """Use GPT-4o vision to extract text from image."""
    with open(path, "rb") as f:
        image_data = base64.b64encode(f.read()).decode()
    
    ext = Path(path).suffix.lower()
    media_type = "image/jpeg" if ext in [".jpg",".jpeg"] else "image/png"
    
    r = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role":"user","content":[
            {"type":"text","text":"Extract all text from this document, preserving structure (tables, line items, headers)."},
            {"type":"image_url","image_url":{"url":f"data:{media_type};base64,{image_data}"}}
        ]}],
    )
    return r.choices[0].message.content

def extract_text(path: str) -> tuple[str, str]:
    """Returns (text, method_used)."""
    suffix = Path(path).suffix.lower()
    if suffix == ".txt":
        return extract_from_text_file(path), "text_file"
    elif suffix in [".png",".jpg",".jpeg"]:
        # Try Tesseract first, fall back to GPT-4o vision
        try:
            import pytesseract
            from PIL import Image
            text = pytesseract.image_to_string(Image.open(path))
            if len(text.strip()) > 50:
                return text, "tesseract"
        except ImportError:
            pass
        return extract_from_image(path), "gpt4o_vision"
    elif suffix == ".pdf":
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(path)
            text = "\n".join(page.get_text() for page in doc)
            return text, "pymupdf"
        except ImportError:
            return f"PDF parsing requires PyMuPDF: pip install pymupdf", "error"
    return "", "unsupported"
