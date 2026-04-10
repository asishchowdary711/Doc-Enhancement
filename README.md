# Document Enhancement System

Local document enhancement application built with:

- FastAPI backend
- React + Vite frontend
- Ollama with `gemma3:4b`

The runnable application lives in `doc-enhancer/`, with:

- `doc-enhancer/backend`
- `doc-enhancer/frontend`

## What the application does

This app lets you upload a document or image, sends the extracted content to a local Gemma model through Ollama, and generates an enhanced output as either:

- PDF
- Word (`.docx`)

Supported inputs include PDF, Word, Excel, CSV, TXT, Markdown, and common image formats.

## Project structure

```text
Doc Enchacement/
|-- README.md
|-- .gitignore
|-- doc-enhancer/
|   |-- backend/
|   |   |-- main.py
|   |   |-- requirements.txt
|   |   `-- venv/               # local only, not tracked
|   `-- frontend/
|       |-- src/
|       |-- public/
|       |-- package.json
|       |-- .env
|       `-- node_modules/       # local only, not tracked
|-- backend-main.py             # earlier source/reference copy
|-- frontend-app.txt            # earlier source/reference copy
|-- requirements.txt            # earlier source/reference copy
`-- setup-guide.md              # earlier source/reference copy
```

## Prerequisites

Install these before running the app:

- Python 3.11 or newer
- Node.js 18 or newer
- Ollama for Windows

Recommended install links:

- Python: [https://www.python.org/downloads/](https://www.python.org/downloads/)
- Node.js: [https://nodejs.org/](https://nodejs.org/)
- Ollama: [https://ollama.com/download](https://ollama.com/download)

## One-time setup

### 1. Pull the Ollama model

Open PowerShell and run:

```powershell
ollama pull gemma3:4b
```

### 2. Backend setup

Open a terminal in `doc-enhancer/backend`:

```powershell
cd "D:\Coding\Doc Enchacement\doc-enhancer\backend"
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Frontend setup

Open a second terminal in `doc-enhancer/frontend`:

```powershell
cd "D:\Coding\Doc Enchacement\doc-enhancer\frontend"
npm install
Copy-Item .env.example .env
```

The frontend should contain:

```env
VITE_API_URL=http://localhost:8000
```

## How to start the application

You need three running pieces:

1. Ollama
2. FastAPI backend
3. Vite frontend

### Terminal 1: Start Ollama

```powershell
ollama serve
```

If Ollama is already running in the background, this step may already be satisfied.

### Terminal 2: Start the backend

```powershell
cd "D:\Coding\Doc Enchacement\doc-enhancer\backend"
.\venv\Scripts\Activate.ps1
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Backend endpoints:

- App API: [http://localhost:8000](http://localhost:8000)
- Swagger docs: [http://localhost:8000/docs](http://localhost:8000/docs)
- Health check: [http://localhost:8000/health](http://localhost:8000/health)

### Terminal 3: Start the frontend

```powershell
cd "D:\Coding\Doc Enchacement\doc-enhancer\frontend"
npm run dev
```

Vite will usually start at:

- [http://localhost:5173](http://localhost:5173)

If port `5173` is already in use, Vite may choose another port and show it in the terminal.

## Detailed steps to access and use the application

1. Start Ollama with `ollama serve`.
2. Start the backend with Uvicorn on port `8000`.
3. Start the frontend with `npm run dev`.
4. Open your browser and go to [http://localhost:5173](http://localhost:5173).
5. Click `Check Backend Status`.
6. Confirm the status badge shows `Gemma3 Ready (gemma3:4b)`.
7. Drag and drop a file or click the upload area to choose one.
8. Select the output format:
   - `PDF`
   - `Word (.docx)`
9. Click `Enhance with Gemma3`.
10. Wait for processing to complete.
11. Click the download button to save the generated file.

## Troubleshooting

### Backend not reachable

If the UI says the backend cannot be reached:

```powershell
cd "D:\Coding\Doc Enchacement\doc-enhancer\backend"
.\venv\Scripts\Activate.ps1
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

Then check:

- [http://localhost:8000/health](http://localhost:8000/health)

### Ollama not reachable

If the UI says Ollama is unavailable:

```powershell
ollama serve
```

### Model not loaded

If the UI says the model is missing:

```powershell
ollama pull gemma3:4b
```

### Frontend does not open

Run:

```powershell
cd "D:\Coding\Doc Enchacement\doc-enhancer\frontend"
npm run dev
```

Then use the exact URL printed by Vite in the terminal.

### Rebuild the frontend

```powershell
cd "D:\Coding\Doc Enchacement\doc-enhancer\frontend"
npm run build
```

## Git repository setup

This folder is intended to be the Git repository root:

- `D:\Coding\Doc Enchacement`

Suggested next commands:

```powershell
git status
git add .
git commit -m "Initial project setup"
```
