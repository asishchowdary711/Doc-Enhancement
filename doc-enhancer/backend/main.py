"""
Document Enhancement System — FastAPI Backend
Model  : gemma3:4b via Ollama (local)
Author : Production-ready, fully documented
"""

import os, io, re, json, base64, textwrap, tempfile, traceback
from pathlib import Path
from typing  import Optional

import httpx
import fitz                          # PyMuPDF  — PDF + image extraction
import docx                          # python-docx — Word read/write
import openpyxl                      # Excel read
import pandas as pd                  # CSV / TSV read
from PIL import Image                # Pillow — image resize/convert

from fastapi            import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses   import StreamingResponse

# Word output
from docx               import Document as DocxDocument
from docx.shared        import Inches, Pt, RGBColor
from docx.enum.text     import WD_ALIGN_PARAGRAPH
from docx.oxml.ns       import qn
from docx.oxml          import OxmlElement

# PDF output
from reportlab.lib.pagesizes   import A4
from reportlab.lib.styles      import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units       import inch
from reportlab.lib             import colors
from reportlab.platypus        import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    Image as RLImage, HRFlowable, PageBreak, ListFlowable, ListItem
)
from reportlab.lib.enums       import TA_LEFT, TA_CENTER, TA_JUSTIFY

# ─── App setup ───────────────────────────────────────────────────────────────
app = FastAPI(title="Doc Enhancement API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

OLLAMA_URL   = os.getenv("OLLAMA_URL",   "http://localhost:11434")
GEMMA_MODEL  = os.getenv("GEMMA_MODEL",  "gemma3:4b")
MAX_IMG_SIZE = (800, 800)          # max image dimensions sent to model
MAX_IMGS     = 6                   # max images extracted per document

# ─── Ollama helper ───────────────────────────────────────────────────────────
def _read_ollama_error(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        payload = None

    if isinstance(payload, dict):
        detail = payload.get("error") or payload.get("message")
        if detail:
            return str(detail)

    text = response.text.strip()
    return text or f"HTTP {response.status_code}"


async def get_ollama_status() -> dict:
    async with httpx.AsyncClient(timeout=10) as client:
        try:
            r = await client.get(f"{OLLAMA_URL}/api/tags")
            r.raise_for_status()
            models = [m.get("name", "") for m in r.json().get("models", []) if m.get("name")]
            ready = GEMMA_MODEL in models
            status = {
                "status": "ok" if ready else "degraded",
                "ollama": "reachable",
                "model": GEMMA_MODEL,
                "model_ready": ready,
                "available": models,
            }
            if not ready:
                status["error"] = (
                    f"Model '{GEMMA_MODEL}' is not installed in Ollama. "
                    f"Run: ollama pull {GEMMA_MODEL}"
                )
            return status
        except httpx.ConnectError:
            return {
                "status": "degraded",
                "ollama": "unreachable",
                "model": GEMMA_MODEL,
                "model_ready": False,
                "available": [],
                "error": f"Cannot reach Ollama at {OLLAMA_URL}. Run: ollama serve",
            }
        except httpx.TimeoutException:
            return {
                "status": "degraded",
                "ollama": "timeout",
                "model": GEMMA_MODEL,
                "model_ready": False,
                "available": [],
                "error": f"Ollama did not respond in time at {OLLAMA_URL}.",
            }
        except httpx.HTTPStatusError as e:
            return {
                "status": "degraded",
                "ollama": "error",
                "model": GEMMA_MODEL,
                "model_ready": False,
                "available": [],
                "error": _read_ollama_error(e.response),
            }
        except Exception as e:
            return {
                "status": "degraded",
                "ollama": "error",
                "model": GEMMA_MODEL,
                "model_ready": False,
                "available": [],
                "error": f"Unexpected Ollama health error: [{type(e).__name__}] {e}",
            }


async def ensure_ollama_ready() -> None:
    status = await get_ollama_status()
    if status.get("ollama") != "reachable":
        raise HTTPException(503, status.get("error") or "Ollama is unavailable.")
    if not status.get("model_ready"):
        raise HTTPException(
            503,
            status.get("error")
            or f"Model '{GEMMA_MODEL}' is not installed in Ollama. Run: ollama pull {GEMMA_MODEL}",
        )


async def call_gemma(prompt: str, images_b64: Optional[list[str]] = None) -> str:
    """
    Call Ollama /api/generate with optional base64 images.
    gemma3:4b supports multimodal input (text + images).
    """
    payload = {
        "model"  : GEMMA_MODEL,
        "prompt" : prompt,
        "stream" : False,
        "options": {"temperature": 0.3, "num_predict": 2048},
    }
    if images_b64:
        payload["images"] = images_b64   # Ollama multimodal field

    async with httpx.AsyncClient(timeout=600.0) as client:
        try:
            r = await client.post(f"{OLLAMA_URL}/api/generate", json=payload)
            r.raise_for_status()
            return r.json().get("response", "").strip()
        except httpx.ConnectError:
            raise HTTPException(503,
                "Cannot reach Ollama. Is it running? → ollama serve")
        except httpx.TimeoutException:
            raise HTTPException(504, f"Ollama timed out while running model '{GEMMA_MODEL}'.")
        except httpx.HTTPStatusError as e:
            detail = _read_ollama_error(e.response)
            lowered = detail.lower()
            if "not found" in lowered or "pull" in lowered:
                raise HTTPException(
                    503,
                    f"Model '{GEMMA_MODEL}' is not installed in Ollama. Run: ollama pull {GEMMA_MODEL}",
                )
            raise HTTPException(502, f"Ollama request failed: {detail}")
        except Exception as e:
            raise HTTPException(500, f"Ollama error: [{type(e).__name__}] {e}")


# ─── Image utilities ─────────────────────────────────────────────────────────
def pil_to_b64(img: Image.Image, fmt="PNG") -> str:
    img.thumbnail(MAX_IMG_SIZE, Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return base64.b64encode(buf.getvalue()).decode()

def img_bytes_to_pil(data: bytes) -> Optional[Image.Image]:
    try:
        return Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:
        return None


# ─── File parsers ─────────────────────────────────────────────────────────────
class ParsedDocument:
    def __init__(self):
        self.text:       str         = ""
        self.images_b64: list[str]   = []   # base64 PNG strings
        self.img_pil:    list[Image.Image] = []   # PIL for output
        self.tables:     list[list]  = []   # list of 2-D lists
        self.filename:   str         = ""
        self.ext:        str         = ""


def parse_pdf(data: bytes) -> ParsedDocument:
    doc = ParsedDocument()
    pdf = fitz.open(stream=data, filetype="pdf")
    texts = []
    for page in pdf:
        texts.append(page.get_text("text"))
        for img_info in page.get_images(full=True)[:MAX_IMGS]:
            xref = img_info[0]
            raw  = pdf.extract_image(xref)
            pil  = img_bytes_to_pil(raw["image"])
            if pil:
                doc.img_pil.append(pil)
                doc.images_b64.append(pil_to_b64(pil))
    doc.text = "\n".join(texts)
    return doc


def parse_docx(data: bytes) -> ParsedDocument:
    doc  = ParsedDocument()
    wdoc = docx.Document(io.BytesIO(data))
    parts = []
    for para in wdoc.paragraphs:
        if para.text.strip():
            parts.append(para.text)
    # Tables
    for tbl in wdoc.tables:
        rows = []
        for row in tbl.rows:
            rows.append([c.text.strip() for c in row.cells])
        doc.tables.append(rows)
        for row in rows:
            parts.append(" | ".join(row))
    # Images from relationships
    for rel in wdoc.part.rels.values():
        if "image" in rel.reltype and len(doc.img_pil) < MAX_IMGS:
            try:
                pil = img_bytes_to_pil(rel.target_part.blob)
                if pil:
                    doc.img_pil.append(pil)
                    doc.images_b64.append(pil_to_b64(pil))
            except Exception:
                pass
    doc.text = "\n".join(parts)
    return doc


def parse_xlsx(data: bytes) -> ParsedDocument:
    doc = ParsedDocument()
    wb  = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    parts = []
    for sheet in wb.worksheets:
        parts.append(f"[Sheet: {sheet.title}]")
        rows = []
        for row in sheet.iter_rows(values_only=True):
            clean = [str(c) if c is not None else "" for c in row]
            if any(c.strip() for c in clean):
                rows.append(clean)
                parts.append(" | ".join(clean))
        if rows:
            doc.tables.append(rows)
        # Embedded images
        for img in getattr(sheet, "_images", [])[:MAX_IMGS]:
            try:
                pil = img_bytes_to_pil(img._data())
                if pil:
                    doc.img_pil.append(pil)
                    doc.images_b64.append(pil_to_b64(pil))
            except Exception:
                pass
    doc.text = "\n".join(parts)
    return doc


def parse_csv(data: bytes) -> ParsedDocument:
    doc = ParsedDocument()
    try:
        df  = pd.read_csv(io.BytesIO(data), encoding="utf-8-sig")
    except Exception:
        df  = pd.read_csv(io.BytesIO(data), encoding="latin-1")
    doc.text   = df.to_string(index=False)
    rows       = [df.columns.tolist()] + df.values.tolist()
    doc.tables = [[[str(c) for c in row] for row in rows]]
    return doc


def parse_txt(data: bytes) -> ParsedDocument:
    doc      = ParsedDocument()
    doc.text = data.decode("utf-8", errors="replace")
    return doc


def parse_image(data: bytes, fname: str) -> ParsedDocument:
    doc = ParsedDocument()
    pil = img_bytes_to_pil(data)
    if pil:
        doc.img_pil.append(pil)
        doc.images_b64.append(pil_to_b64(pil))
        doc.text = f"[Image file: {fname}]"
    return doc


def dispatch_parser(data: bytes, filename: str) -> ParsedDocument:
    ext = Path(filename).suffix.lower().lstrip(".")
    parsers = {
        "pdf" : parse_pdf,
        "docx": parse_docx,
        "doc" : parse_docx,
        "xlsx": parse_xlsx,
        "xls" : parse_xlsx,
        "csv" : parse_csv,
        "tsv" : parse_csv,
        "txt" : parse_txt,
        "md"  : parse_txt,
    }
    if ext in ("png","jpg","jpeg","gif","bmp","webp","tiff"):
        d = parse_image(data, filename)
    elif ext in parsers:
        d = parsers[ext](data)
    else:
        # fallback: treat as text
        d = parse_txt(data)
    d.filename = filename
    d.ext      = ext
    return d


# ─── Gemma prompt builder ────────────────────────────────────────────────────
ENHANCE_PROMPT = textwrap.dedent("""
You are an expert business document analyst and editor.

Analyze the following document content carefully and return a JSON object.
Respond with ONLY valid JSON — no markdown fences, no explanation.

JSON schema (strict):
{{
  "title": "string",
  "executive_summary": "string (3-5 clear professional sentences)",
  "key_findings": ["string", ...],
  "sections": [
    {{
      "heading": "string",
      "type": "text|bullets|table|observation|query|feedback|image_analysis",
      "role": "BA|Developer|QA|General",
      "content": "string",
      "bullets": ["string"],
      "rows": [["col1","col2"], ["v1","v2"]],
      "image_note": "string or omit"
    }}
  ],
  "recommendations": ["string", ...],
  "improvements": ["string", ...]
}}

Rules:
- Rewrite all text professionally and concisely.
- For tables include a header row as rows[0].
- Use "bullets" type with a "bullets" array for list content.
- Use "table" type with a "rows" array for tabular content.
- For all other types use "content" string.
- Do not invent facts. Summarize faithfully.
- If images are provided, add an "image_analysis" section describing each.

Document filename: {filename}
Document content:
{content}
""")


# ─── Output builders ──────────────────────────────────────────────────────────

# ── Word (.docx) ──────────────────────────────────────────────────────────────
def set_cell_bg(cell, hex_color: str):
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd  = OxmlElement("w:shd")
    shd.set(qn("w:val"),   "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"),  hex_color)
    tcPr.append(shd)


def build_word(result: dict, img_pils: list, filename: str) -> bytes:
    doc = DocxDocument()

    # Page margins
    for section in doc.sections:
        section.top_margin    = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin   = Inches(1.2)
        section.right_margin  = Inches(1.2)

    def h(text, level=1):
        p = doc.add_heading(text, level=level)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        run = p.runs[0] if p.runs else p.add_run(text)
        run.font.color.rgb = RGBColor(0x1E, 0x3A, 0x5F) if level==1 \
                        else RGBColor(0x1E, 0x40, 0xAF) if level==2 \
                        else RGBColor(0x1D, 0x4E, 0xD8)
        return p

    def body(text, italic=False, color=None):
        p = doc.add_paragraph()
        r = p.add_run(str(text))
        r.font.size = Pt(11)
        if italic: r.font.italic = True
        if color:  r.font.color.rgb = RGBColor(*color)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        return p

    def add_table(rows):
        if not rows: return
        tbl = doc.add_table(rows=len(rows), cols=len(rows[0]))
        tbl.style = "Table Grid"
        for ri, row in enumerate(rows):
            for ci, val in enumerate(row):
                cell = tbl.rows[ri].cells[ci]
                cell.text = str(val)
                run = cell.paragraphs[0].runs
                if run: run[0].font.size = Pt(10)
                if ri == 0:
                    if run: run[0].font.bold = True; run[0].font.color.rgb = RGBColor(0xFF,0xFF,0xFF)
                    set_cell_bg(cell, "1E40AF")
                elif ri % 2 == 0:
                    set_cell_bg(cell, "EFF6FF")
        doc.add_paragraph()

    def add_image(pil: Image.Image, caption=""):
        buf = io.BytesIO()
        pil.thumbnail((500, 400), Image.LANCZOS)
        pil.save(buf, format="PNG")
        buf.seek(0)
        try:
            doc.add_picture(buf, width=Inches(4.5))
            last = doc.paragraphs[-1]
            last.alignment = WD_ALIGN_PARAGRAPH.CENTER
            if caption:
                cp = doc.add_paragraph(caption)
                cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cp.runs[0].font.italic = True
                cp.runs[0].font.size   = Pt(9)
        except Exception:
            pass

    # ── Title ──
    t = doc.add_heading(result.get("title","Enhanced Document"), 0)
    t.runs[0].font.color.rgb = RGBColor(0x1E,0x3A,0x5F)
    t.runs[0].font.size      = Pt(22)

    # ── Summary box ──
    es = result.get("executive_summary","")
    if es:
        h("Executive Summary", 2)
        body(es, italic=True, color=(0x1E,0x40,0xAF))

    # ── Key findings ──
    kf = result.get("key_findings",[])
    if kf:
        h("Key Findings", 2)
        for f in kf:
            p = doc.add_paragraph(f"→  {f}", style="List Bullet")
            p.runs[0].font.color.rgb = RGBColor(0x06,0x5F,0x46)

    # ── Sections ──
    h("Document Analysis", 1)
    for s in result.get("sections",[]):
        if s.get("heading"):
            h(s["heading"], 2)
        stype = s.get("type","text")
        if stype == "table" and s.get("rows"):
            add_table(s["rows"])
        elif stype == "bullets" and s.get("bullets"):
            for b in s["bullets"]:
                doc.add_paragraph(b, style="List Bullet")
        else:
            body(s.get("content",""))
        if s.get("image_note"):
            body(f"🖼  {s['image_note']}", italic=True, color=(0x92,0x40,0x0E))

    # ── Embedded images ──
    if img_pils:
        h("Document Images", 1)
        for i, pil in enumerate(img_pils):
            add_image(pil, f"Image {i+1} extracted from {filename}")

    # ── Recommendations ──
    recs = result.get("recommendations",[])
    if recs:
        h("Recommendations", 1)
        for r in recs:
            doc.add_paragraph(f"•  {r}", style="List Bullet")

    # ── Improvements ──
    impr = result.get("improvements",[])
    if impr:
        h("Improvements Made", 2)
        for im in impr:
            p = doc.add_paragraph(f"→  {im}")
            p.runs[0].font.color.rgb = RGBColor(0x06,0x5F,0x46)
            p.runs[0].font.size      = Pt(10)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()


# ── PDF (ReportLab) ────────────────────────────────────────────────────────────
def build_pdf(result: dict, img_pils: list, filename: str) -> bytes:
    buf    = io.BytesIO()
    doc    = SimpleDocTemplate(buf, pagesize=A4,
                               leftMargin=inch, rightMargin=inch,
                               topMargin=inch,  bottomMargin=inch)
    styles = getSampleStyleSheet()
    story  = []

    # Custom styles
    def S(name, **kw):
        base = kw.pop("base","Normal")
        return ParagraphStyle(name, parent=styles[base], **kw)

    s_title  = S("T",  fontSize=22, textColor=colors.HexColor("#1E3A5F"),
                       spaceAfter=8, fontName="Helvetica-Bold")
    s_h1     = S("H1", fontSize=15, textColor=colors.HexColor("#1E40AF"),
                       spaceBefore=14, spaceAfter=6, fontName="Helvetica-Bold")
    s_h2     = S("H2", fontSize=13, textColor=colors.HexColor("#1D4ED8"),
                       spaceBefore=10, spaceAfter=4, fontName="Helvetica-Bold")
    s_body   = S("B",  fontSize=10, leading=16, alignment=TA_JUSTIFY,
                       spaceAfter=6)
    s_italic = S("I",  fontSize=10, leading=16, textColor=colors.HexColor("#1E40AF"),
                       alignment=TA_JUSTIFY, fontName="Helvetica-Oblique")
    s_bullet = S("BL", fontSize=10, leading=15, leftIndent=16,
                       bulletIndent=6, spaceAfter=3)
    s_green  = S("G",  fontSize=10, textColor=colors.HexColor("#065F46"),
                       leading=15, leftIndent=12)
    s_img    = S("IM", fontSize=9,  textColor=colors.HexColor("#92400E"),
                       fontName="Helvetica-Oblique", alignment=TA_CENTER)
    s_cap    = S("CP", fontSize=9,  textColor=colors.gray,
                       alignment=TA_CENTER, fontName="Helvetica-Oblique")

    def add_table_rl(rows):
        if not rows: return
        col_count = max(len(r) for r in rows)
        col_w = (doc.width) / col_count
        data  = [[str(c) for c in row] for row in rows]
        tbl   = Table(data, colWidths=[col_w]*col_count, repeatRows=1)
        tbl.setStyle(TableStyle([
            ("BACKGROUND",  (0,0), (-1,0),  colors.HexColor("#1E40AF")),
            ("TEXTCOLOR",   (0,0), (-1,0),  colors.white),
            ("FONTNAME",    (0,0), (-1,0),  "Helvetica-Bold"),
            ("FONTSIZE",    (0,0), (-1,-1), 9),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, colors.HexColor("#EFF6FF")]),
            ("GRID",        (0,0), (-1,-1), 0.5, colors.HexColor("#BFDBFE")),
            ("LEFTPADDING", (0,0), (-1,-1), 6),
            ("RIGHTPADDING",(0,0), (-1,-1), 6),
            ("TOPPADDING",  (0,0), (-1,-1), 4),
            ("BOTTOMPADDING",(0,0),(-1,-1), 4),
            ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
        ]))
        story.append(tbl)
        story.append(Spacer(1, 8))

    def add_image_rl(pil: Image.Image, caption=""):
        buf2 = io.BytesIO()
        pil.thumbnail((400, 340), Image.LANCZOS)
        pil.save(buf2, format="PNG")
        buf2.seek(0)
        try:
            img_w, img_h = pil.size
            ratio = min(4*inch/img_w, 3.4*inch/img_h, 1.0)
            story.append(RLImage(buf2, width=img_w*ratio, height=img_h*ratio))
            if caption:
                story.append(Paragraph(caption, s_cap))
            story.append(Spacer(1, 8))
        except Exception:
            pass

    # ── Title ──
    story.append(Paragraph(result.get("title","Enhanced Document"), s_title))
    story.append(HRFlowable(width="100%", thickness=2,
                             color=colors.HexColor("#3B82F6"), spaceAfter=10))

    # ── Executive Summary ──
    es = result.get("executive_summary","")
    if es:
        story.append(Paragraph("Executive Summary", s_h1))
        story.append(Paragraph(es, s_italic))
        story.append(Spacer(1, 8))

    # ── Key Findings ──
    kf = result.get("key_findings",[])
    if kf:
        story.append(Paragraph("Key Findings", s_h1))
        items = [ListItem(Paragraph(f, s_bullet)) for f in kf]
        story.append(ListFlowable(items, bulletType="bullet", start="•"))
        story.append(Spacer(1, 8))

    # ── Sections ──
    story.append(Paragraph("Document Analysis", s_h1))
    story.append(HRFlowable(width="100%", thickness=1,
                             color=colors.HexColor("#BFDBFE"), spaceAfter=6))
    for s in result.get("sections",[]):
        if s.get("heading"):
            story.append(Paragraph(s["heading"], s_h2))
        stype = s.get("type","text")
        if stype == "table" and s.get("rows"):
            add_table_rl(s["rows"])
        elif stype == "bullets" and s.get("bullets"):
            items = [ListItem(Paragraph(b, s_bullet)) for b in s["bullets"]]
            story.append(ListFlowable(items, bulletType="bullet", start="•"))
        else:
            story.append(Paragraph(str(s.get("content","")), s_body))
        if s.get("image_note"):
            story.append(Paragraph(f"🖼 {s['image_note']}", s_img))
        story.append(Spacer(1, 4))

    # ── Embedded Images ──
    if img_pils:
        story.append(PageBreak())
        story.append(Paragraph("Document Images", s_h1))
        story.append(HRFlowable(width="100%", thickness=1,
                                 color=colors.HexColor("#BFDBFE"), spaceAfter=8))
        for i, pil in enumerate(img_pils):
            add_image_rl(pil, f"Image {i+1} — extracted from {filename}")

    # ── Recommendations ──
    recs = result.get("recommendations",[])
    if recs:
        story.append(Spacer(1, 12))
        story.append(Paragraph("Recommendations", s_h1))
        items = [ListItem(Paragraph(r, s_bullet)) for r in recs]
        story.append(ListFlowable(items, bulletType="bullet", start="•"))

    # ── Improvements ──
    impr = result.get("improvements",[])
    if impr:
        story.append(Spacer(1, 12))
        story.append(Paragraph("Improvements Made", s_h2))
        for im in impr:
            story.append(Paragraph(f"→  {im}", s_green))

    doc.build(story)
    buf.seek(0)
    return buf.read()


# ─── API Endpoints ────────────────────────────────────────────────────────────
@app.get("/health")
async def health():
    """Check Ollama + model availability."""
    return await get_ollama_status()


@app.post("/enhance")
async def enhance(
    file:        UploadFile = File(...),
    output_type: str        = Form("pdf"),   # "pdf" or "word"
):
    """
    Main endpoint:
    1. Parse uploaded file (any format)
    2. Extract text + images
    3. Call Gemma3:4b via Ollama
    4. Build Word or PDF output
    5. Return as downloadable stream
    """
    await ensure_ollama_ready()

    data     = await file.read()
    filename = file.filename or "document"

    # 1. Parse
    try:
        parsed = dispatch_parser(data, filename)
    except Exception as e:
        raise HTTPException(400, f"File parsing failed: {e}")

    if not parsed.text.strip() and not parsed.images_b64:
        raise HTTPException(400, "No extractable content found in the file.")

    # Truncate text to stay within model context (≈8k tokens ≈ 32k chars)
    content_excerpt = parsed.text[:28000] if parsed.text else "[No text content]"

    # 2. Build prompt and call Gemma
    prompt = ENHANCE_PROMPT.format(
        filename=filename,
        content=content_excerpt,
    )
    raw = await call_gemma(prompt, images_b64=parsed.images_b64[:MAX_IMGS])

    # 3. Parse JSON from model response
    # Strip any accidental markdown fences
    clean = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE)
    # Extract first JSON object
    m = re.search(r"\{.*\}", clean, re.DOTALL)
    if not m:
        raise HTTPException(500, f"Model did not return valid JSON.\nRaw: {raw[:500]}")
    try:
        result = json.loads(m.group())
    except json.JSONDecodeError as e:
        raise HTTPException(500, f"JSON parse error: {e}\nRaw: {raw[:500]}")

    # 4. Build output
    if output_type.lower() == "word":
        out_bytes = build_word(result, parsed.img_pil, filename)
        media     = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        suffix    = "docx"
    else:
        out_bytes = build_pdf(result, parsed.img_pil, filename)
        media     = "application/pdf"
        suffix    = "pdf"

    stem     = Path(filename).stem
    out_name = f"{stem}_enhanced.{suffix}"

    return StreamingResponse(
        io.BytesIO(out_bytes),
        media_type=media,
        headers={"Content-Disposition": f'attachment; filename="{out_name}"'},
    )
