# Document Enhancement System — Local Setup Guide

## Prerequisites
- Python 3.11+
- Node.js 18+
- [Ollama](https://ollama.com/download) installed

---

## Step 1 — Install & Start Ollama

```bash
# macOS / Linux
curl -fsSL https://ollama.com/install.sh | sh

# Windows: download installer from https://ollama.com/download

# Pull Gemma3 4B model (~3.3 GB)
ollama pull gemma3:4b

# Start Ollama server (keep this terminal open)
ollama serve
```

---

## Step 2 — Backend Setup

```bash
# Create project structure
mkdir doc-enhancer && cd doc-enhancer
mkdir backend frontend

# Copy main.py and requirements.txt into backend/
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start backend
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Backend runs at: **http://localhost:8000**  
API docs at:     **http://localhost:8000/docs**

---

## Step 3 — Frontend Setup

```bash
# In a new terminal, from doc-enhancer/
cd frontend

# Scaffold Vite + React project
npm create vite@latest . -- --template react
# When prompted: select "React" and "JavaScript"

# Install deps
npm install

# Replace src/App.jsx with the provided App.jsx

# Create .env file
echo "VITE_API_URL=http://localhost:8000" > .env

# Start frontend
npm run dev
```

Frontend runs at: **http://localhost:5173**

---

## Project File Structure

```
doc-enhancer/
├── backend/
│   ├── main.py              ← FastAPI app + Gemma3 integration
│   ├── requirements.txt     ← Python dependencies
│   └── venv/                ← Python virtual environment
│
└── frontend/
    ├── src/
    │   └── App.jsx          ← React UI
    ├── .env                 ← VITE_API_URL=http://localhost:8000
    ├── index.html
    └── package.json
```

---

## Supported Input Formats

| Format | Extension | Images Extracted |
|--------|-----------|-----------------|
| PDF    | .pdf      | ✅ Yes           |
| Word   | .docx .doc | ✅ Yes          |
| Excel  | .xlsx .xls | ✅ If embedded  |
| CSV/TSV| .csv .tsv | ❌ N/A           |
| Text   | .txt .md  | ❌ N/A           |
| Images | .png .jpg .jpeg .webp .tiff .bmp | ✅ Direct |

## Output Formats
- **PDF** — styled, print-ready, with embedded images
- **Word (.docx)** — fully editable, styled with headings/tables/images

---

## Environment Variables (backend)

| Variable     | Default                  | Description           |
|--------------|--------------------------|-----------------------|
| OLLAMA_URL   | http://localhost:11434   | Ollama server URL     |
| GEMMA_MODEL  | gemma3:4b                | Model name in Ollama  |

```bash
# Override example
OLLAMA_URL=http://192.168.1.10:11434 GEMMA_MODEL=gemma3:12b uvicorn main:app
```

---

## Troubleshooting

**"Cannot reach Ollama"**  
→ Run `ollama serve` in a terminal before starting the backend.

**"Model not ready"**  
→ Run `ollama pull gemma3:4b` to download the model first.

**Slow processing**  
→ Normal for CPU-only. Gemma3:4b takes ~30–90s per doc on CPU.  
→ If you have an NVIDIA GPU, Ollama uses it automatically.

**Large PDFs / very long docs**  
→ Text is capped at 28,000 characters before sending to the model.  
→ Split large documents before uploading if needed.

**CORS error in browser**  
→ Make sure backend is running on port 8000 and frontend `.env` is correct.

---

## Optional: Faster model (if GPU available)
```bash
ollama pull gemma3:12b    # Higher quality, needs ~8 GB VRAM
ollama pull gemma3:27b    # Best quality, needs ~18 GB VRAM
```
Change `GEMMA_MODEL=gemma3:12b` in your environment.
