/**
 * Document Enhancement System — React Frontend
 * Connects to FastAPI backend → Gemma3:4b via Ollama
 */

import { useCallback, useEffect, useRef, useState } from "react";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";
const DEFAULT_MODEL = "gemma3:4b";

const ACCEPTED = [
  ".pdf",".docx",".doc",".xlsx",".xls",
  ".csv",".tsv",".txt",".md",
  ".png",".jpg",".jpeg",".webp",".tiff",".bmp",
];

const FILE_ICONS = {
  pdf:"📕", docx:"📘", doc:"📘", xlsx:"📗", xls:"📗",
  csv:"📊", tsv:"📊", txt:"📄", md:"📝",
  png:"🖼", jpg:"🖼", jpeg:"🖼", webp:"🖼", tiff:"🖼", bmp:"🖼",
};

const EXT_COLORS = {
  pdf:"#dc2626", docx:"#2563eb", doc:"#2563eb",
  xlsx:"#16a34a", xls:"#16a34a", csv:"#0891b2",
  txt:"#6b7280", md:"#7c3aed",
  png:"#d97706", jpg:"#d97706", jpeg:"#d97706",
};

function fmt(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024*1024) return `${(bytes/1024).toFixed(1)} KB`;
  return `${(bytes/(1024*1024)).toFixed(1)} MB`;
}

function ext(filename) {
  return filename.split(".").pop().toLowerCase();
}

function getBlockingReason(status) {
  const model = status?.model || DEFAULT_MODEL;

  if (!status) return "";
  if (status.backend === "unreachable") {
    return `Cannot reach the backend at ${API}. Start the FastAPI server and retry.`;
  }
  if (status.ollama === "unreachable") {
    return "Ollama is not running. Start it with: ollama serve";
  }
  if (status.ollama === "timeout") {
    return "Ollama is taking too long to respond. Check the local service and retry.";
  }
  if (status.ollama === "error") {
    return status.error || "Ollama returned an unexpected error.";
  }
  if (!status.model_ready) {
    return `Model '${model}' is not installed. Run: ollama pull ${model}`;
  }
  return "";
}

// ─── Sub-components ──────────────────────────────────────────────────────────

function HealthBadge({ status }) {
  const ok = status?.model_ready;
  const backendDown = status?.backend === "unreachable";
  const ollamaDown = status?.ollama === "unreachable";
  const hardDown = backendDown || ollamaDown || status?.ollama === "error";
  const label = ok
    ? `Gemma3 Ready (${status.model || DEFAULT_MODEL})`
    : backendDown
      ? "Backend Unreachable"
      : ollamaDown
        ? "Ollama Unreachable"
        : status?.ollama === "error"
          ? "Ollama Error"
          : "Model Not Loaded";
  return (
    <div style={{ display:"flex", alignItems:"center", gap:6,
      background: ok?"#f0fdf4": hardDown?"#fef2f2":"#fffbeb",
      border:`1px solid ${ok?"#86efac":hardDown?"#fca5a5":"#fde68a"}`,
      borderRadius:20, padding:"4px 12px", fontSize:12, fontWeight:600,
      color: ok?"#065f46":hardDown?"#b91c1c":"#92400e" }}>
      <span style={{width:8,height:8,borderRadius:"50%",
        background:ok?"#22c55e":hardDown?"#ef4444":"#f59e0b",
        display:"inline-block"}}/>
      {label}
    </div>
  );
}

function DropZone({ onFile, disabled }) {
  const [drag, setDrag] = useState(false);
  const ref = useRef();

  const handle = useCallback((f) => {
    if (f && ACCEPTED.some(a => f.name.toLowerCase().endsWith(a))) onFile(f);
    else alert("Unsupported file type. Accepted: " + ACCEPTED.join(", "));
  }, [onFile]);

  return (
    <div
      onDragOver={e=>{e.preventDefault(); if(!disabled) setDrag(true);}}
      onDragLeave={()=>setDrag(false)}
      onDrop={e=>{e.preventDefault(); setDrag(false); if(!disabled) handle(e.dataTransfer.files[0]);}}
      onClick={()=>{ if(!disabled) ref.current.click(); }}
      style={{
        border:`2.5px dashed ${drag?"#3b82f6":"#d1d5db"}`,
        background:drag?"#eff6ff":disabled?"#f9fafb":"#ffffff",
        borderRadius:16, padding:"52px 32px", textAlign:"center",
        cursor:disabled?"not-allowed":"pointer", transition:"all .2s",
        opacity:disabled?0.6:1,
      }}>
      <input ref={ref} type="file" accept={ACCEPTED.join(",")}
        style={{display:"none"}} onChange={e=>e.target.files[0]&&handle(e.target.files[0])}/>
      <div style={{fontSize:56, marginBottom:14}}>📂</div>
      <p style={{fontWeight:700, fontSize:18, color:"#111827", margin:"0 0 6px"}}>
        Drop any document here
      </p>
      <p style={{color:"#6b7280", fontSize:13, margin:0}}>
        PDF · Word · Excel · CSV · TXT · Images — click to browse
      </p>
      <div style={{marginTop:16, display:"flex", flexWrap:"wrap",
        justifyContent:"center", gap:6}}>
        {["PDF","DOCX","XLSX","CSV","TXT","PNG","JPG","MD"].map(t=>(
          <span key={t} style={{fontSize:10, fontWeight:700, padding:"3px 8px",
            background:"#f3f4f6", borderRadius:6, color:"#6b7280",
            border:"1px solid #e5e7eb"}}>{t}</span>
        ))}
      </div>
    </div>
  );
}

function FilePill({ file, onRemove }) {
  const e    = ext(file.name);
  const icon = FILE_ICONS[e] || "📄";
  const col  = EXT_COLORS[e] || "#6b7280";
  return (
    <div style={{display:"flex", alignItems:"center", gap:12,
      background:"#f9fafb", border:"1px solid #e5e7eb",
      borderRadius:12, padding:"12px 16px"}}>
      <span style={{fontSize:32}}>{icon}</span>
      <div style={{flex:1, minWidth:0}}>
        <p style={{fontWeight:700, fontSize:14, color:"#111827",
          margin:0, overflow:"hidden", textOverflow:"ellipsis", whiteSpace:"nowrap"}}>
          {file.name}
        </p>
        <div style={{display:"flex", gap:8, marginTop:4}}>
          <span style={{fontSize:11, fontWeight:700, padding:"2px 7px",
            background:`${col}18`, color:col, borderRadius:6,
            border:`1px solid ${col}33`, textTransform:"uppercase"}}>
            {e}
          </span>
          <span style={{fontSize:11, color:"#9ca3af"}}>{fmt(file.size)}</span>
        </div>
      </div>
      <button onClick={onRemove}
        style={{background:"none", border:"none", cursor:"pointer",
          color:"#9ca3af", fontSize:20, lineHeight:1}}>✕</button>
    </div>
  );
}

function OutputToggle({ value, onChange }) {
  return (
    <div>
      <label style={{fontSize:12, fontWeight:700, color:"#374151",
        textTransform:"uppercase", letterSpacing:1, display:"block", marginBottom:8}}>
        Output Format
      </label>
      <div style={{display:"grid", gridTemplateColumns:"1fr 1fr", gap:10}}>
        {[
          {val:"pdf",  icon:"📕", label:"PDF",  sub:"Portable, print-ready"},
          {val:"word", icon:"📘", label:"Word (.docx)", sub:"Editable document"},
        ].map(o=>(
          <div key={o.val} onClick={()=>onChange(o.val)}
            style={{border:`2px solid ${value===o.val?"#2563eb":"#e5e7eb"}`,
              background:value===o.val?"#eff6ff":"#fff",
              borderRadius:10, padding:"12px 14px", cursor:"pointer",
              transition:"all .15s"}}>
            <div style={{fontSize:22, marginBottom:4}}>{o.icon}</div>
            <p style={{fontWeight:700, fontSize:13,
              color:value===o.val?"#1e40af":"#374151", margin:0}}>{o.label}</p>
            <p style={{fontSize:11, color:"#9ca3af", margin:0}}>{o.sub}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function ProgressBar({ pct, label }) {
  return (
    <div>
      <div style={{display:"flex", justifyContent:"space-between",
        fontSize:12, fontWeight:600, color:"#374151", marginBottom:6}}>
        <span>{label}</span><span>{pct}%</span>
      </div>
      <div style={{height:8, background:"#e5e7eb", borderRadius:99, overflow:"hidden"}}>
        <div style={{height:"100%", width:`${pct}%`,
          background:"linear-gradient(90deg,#2563eb,#7c3aed)",
          borderRadius:99, transition:"width .4s ease"}}/>
      </div>
    </div>
  );
}

// ─── Main App ─────────────────────────────────────────────────────────────────
export default function App() {
  const [file,       setFile]       = useState(null);
  const [outputFmt,  setOutputFmt]  = useState("pdf");
  const [loading,    setLoading]    = useState(false);
  const [progress,   setProgress]   = useState({ pct:0, label:"" });
  const [error,      setError]      = useState("");
  const [done,       setDone]       = useState(null);   // {name, url, size}
  const [health,     setHealth]     = useState(null);
  const [healthLoad, setHealthLoad] = useState(false);

  const clearDone = useCallback(() => {
    setDone(current => {
      if (current?.url) {
        URL.revokeObjectURL(current.url);
      }
      return null;
    });
  }, []);

  const reset = () => {
    setFile(null); setError(""); clearDone();
    setProgress({pct:0,label:""});
  };

  const checkHealth = useCallback(async () => {
    setHealthLoad(true);
    try {
      const r = await fetch(`${API}/health`);
      if (!r.ok) {
        throw new Error(`Health check failed with status ${r.status}`);
      }
      const d = await r.json();
      setHealth({ backend:"reachable", model:d.model || DEFAULT_MODEL, ...d });
    } catch (e) {
      setHealth({
        status:"degraded",
        backend:"unreachable",
        ollama:"unknown",
        model:DEFAULT_MODEL,
        model_ready:false,
        available:[],
        error:e instanceof Error ? e.message : "Cannot reach backend.",
      });
    } finally {
      setHealthLoad(false);
    }
  }, []);

  useEffect(() => {
    checkHealth();
  }, [checkHealth]);

  useEffect(() => {
    if (file) {
      checkHealth();
    }
  }, [file, checkHealth]);

  useEffect(() => {
    if (!done?.url) return undefined;
    return () => URL.revokeObjectURL(done.url);
  }, [done]);

  const blockingReason = getBlockingReason(health);
  const submitDisabled = loading || healthLoad || !file || Boolean(blockingReason);
  const submitLabel = loading
    ? "Processing with Gemma3..."
    : healthLoad || !health
      ? "Checking backend status..."
      : health?.backend === "unreachable"
        ? "Start backend to continue"
        : health?.ollama === "unreachable"
          ? "Start Ollama to continue"
          : blockingReason
            ? `Pull ${health?.model || DEFAULT_MODEL} to continue`
            : "Enhance with Gemma3";

  const handleSubmit = async () => {
    if (!file) return;
    if (healthLoad || blockingReason) {
      setError(healthLoad ? "Checking backend status. Please wait a moment and try again." : blockingReason);
      if (!healthLoad) {
        checkHealth();
      }
      return;
    }
    setLoading(true); setError(""); clearDone();

    const steps = [
      { pct:10, label:"Uploading file…"             },
      { pct:30, label:"Parsing document content…"   },
      { pct:55, label:"Gemma3 analysing document…"  },
      { pct:80, label:"Building enhanced output…"   },
      { pct:95, label:"Finalising…"                 },
    ];
    let si = 0;
    const tick = setInterval(()=>{
      if (si < steps.length) { setProgress(steps[si++]); }
    }, 1200);

    try {
      const fd = new FormData();
      fd.append("file",        file);
      fd.append("output_type", outputFmt);

      const res = await fetch(`${API}/enhance`, { method:"POST", body:fd });
      clearInterval(tick);

      if (!res.ok) {
        const err = await res.json().catch(()=>({detail:"Unknown server error"}));
        throw new Error(err.detail || "Server error");
      }

      const blob = await res.blob();
      const url  = URL.createObjectURL(blob);
      const cd   = res.headers.get("Content-Disposition") || "";
      const name = cd.match(/filename="([^"]+)"/)?.[1]
                || `${file.name.split(".")[0]}_enhanced.${outputFmt==="word"?"docx":"pdf"}`;

      setProgress({pct:100, label:"Complete!"});
      setDone(current => {
        if (current?.url) {
          URL.revokeObjectURL(current.url);
        }
        return {name, url, size:blob.size};
      });
    } catch(e) {
      clearInterval(tick);
      setError(e.message);
      checkHealth();
    } finally {
      setLoading(false);
    }
  };

  // ── UI ──────────────────────────────────────────────────────────────────────
  return (
    <div style={{minHeight:"100vh",
      background:"linear-gradient(135deg,#f0f4ff 0%,#faf5ff 50%,#f0fdf4 100%)",
      padding:24, fontFamily:"system-ui,-apple-system,sans-serif"}}>
      <div style={{maxWidth:680, margin:"0 auto"}}>

        {/* Header */}
        <div style={{textAlign:"center", marginBottom:32}}>
          <div style={{display:"inline-flex", alignItems:"center", gap:8,
            background:"#fff", border:"1px solid #e5e7eb",
            borderRadius:99, padding:"6px 16px", marginBottom:14,
            boxShadow:"0 1px 4px #00000010"}}>
            <span style={{width:8,height:8,borderRadius:"50%",
              background:"#22c55e",display:"inline-block",
              boxShadow:"0 0 6px #22c55e"}}/>
            <span style={{fontSize:12,fontWeight:700,color:"#374151"}}>
              Powered by Gemma3:4b · Local · Private
            </span>
          </div>
          <h1 style={{fontSize:30, fontWeight:800, color:"#111827",
            margin:"0 0 8px", lineHeight:1.2}}>
            Document Enhancement System
          </h1>
          <p style={{color:"#6b7280", fontSize:14, margin:0}}>
            Upload any file → AI summarises & enhances → Download as Word or PDF
          </p>
        </div>

        {/* Health checker */}
        <div style={{display:"flex", justifyContent:"center", marginBottom:24, gap:10}}>
          <button onClick={checkHealth} disabled={healthLoad}
            style={{background:"#fff", border:"1px solid #e5e7eb", borderRadius:8,
              padding:"6px 14px", fontSize:12, fontWeight:600, cursor:"pointer",
              color:"#374151", display:"flex", alignItems:"center", gap:6}}>
            {healthLoad
              ? <><span style={{width:12,height:12,border:"2px solid #d1d5db",
                  borderTop:"2px solid #6b7280",borderRadius:"50%",
                  animation:"spin .7s linear infinite",display:"inline-block"}}/>
                  Checking…</>
              : "🔍  Check Backend Status"}
          </button>
          {health && <HealthBadge status={health}/>}
        </div>

        {/* Main card */}
        <div style={{background:"#fff", border:"1px solid #e5e7eb",
          borderRadius:18, padding:28, boxShadow:"0 2px 12px #00000008"}}>

          {/* Drop zone / file pill */}
          {!file ? (
            <DropZone onFile={setFile} disabled={loading}/>
          ) : (
            <div style={{display:"flex",flexDirection:"column",gap:12}}>
              <FilePill file={file} onRemove={reset}/>

              {/* Output format */}
              <div style={{borderTop:"1px solid #f3f4f6",paddingTop:18}}>
                <OutputToggle value={outputFmt} onChange={setOutputFmt}/>
              </div>

              {/* Progress */}
              {loading && (
                <div style={{borderTop:"1px solid #f3f4f6",paddingTop:16}}>
                  <ProgressBar pct={progress.pct} label={progress.label}/>
                  <p style={{fontSize:12,color:"#6b7280",textAlign:"center",marginTop:10}}>
                    Gemma3 is processing — this may take 30–90 seconds depending on file size.
                  </p>
                </div>
              )}

              {!loading && (healthLoad || blockingReason) && (
                <div style={{background:"#fffbeb",border:"1px solid #fde68a",
                  borderRadius:10,padding:"12px 16px",color:"#92400e",fontSize:13}}>
                  <strong>Runtime check:</strong>{" "}
                  {healthLoad ? "Checking backend status..." : blockingReason}
                </div>
              )}

              {/* Error */}
              {error && (
                <div style={{background:"#fef2f2",border:"1px solid #fca5a5",
                  borderRadius:10,padding:"12px 16px",color:"#b91c1c",fontSize:13}}>
                  <strong>Error:</strong> {error}
                  {((error.includes("Ollama") || error.includes("Model '")) && health?.backend !== "unreachable") && (
                    <div style={{marginTop:8,fontSize:12,color:"#7f1d1d",
                      background:"#fff0f0",padding:"8px 10px",borderRadius:6,fontFamily:"monospace"}}>
                      → Make sure Ollama is running: <strong>ollama serve</strong><br/>
                      → Pull the model first: <strong>ollama pull gemma3:4b</strong>
                    </div>
                  )}
                </div>
              )}

              {/* Success */}
              {done && (
                <div style={{background:"#f0fdf4",border:"2px solid #86efac",
                  borderRadius:12,padding:"16px 18px"}}>
                  <p style={{fontSize:13,fontWeight:700,color:"#065f46",
                    margin:"0 0 12px"}}>✅ Enhancement complete!</p>
                  <a href={done.url} download={done.name}
                    style={{display:"flex",alignItems:"center",justifyContent:"center",
                      gap:8,background:"#16a34a",color:"#fff",fontWeight:700,
                      fontSize:14,padding:"11px 0",borderRadius:10,
                      textDecoration:"none",width:"100%"}}>
                    ⬇  Download {done.name}
                    <span style={{fontSize:11,opacity:0.8}}>({fmt(done.size)})</span>
                  </a>
                  <button onClick={reset}
                    style={{marginTop:10,width:"100%",background:"none",
                      border:"1px solid #d1fae5",borderRadius:10,padding:"8px 0",
                      color:"#065f46",fontWeight:600,fontSize:13,cursor:"pointer"}}>
                    ↩ Process another file
                  </button>
                </div>
              )}

              {/* Submit */}
              {!done && (
                <button onClick={handleSubmit} title={submitLabel}
                  disabled={submitDisabled}
                  style={{background:submitDisabled?"#93c5fd":"#2563eb",color:"#fff",
                    border:"none",borderRadius:12,padding:"13px 0",
                    fontWeight:700,fontSize:15,cursor:submitDisabled?"not-allowed":"pointer",
                    width:"100%",display:"flex",alignItems:"center",
                    justifyContent:"center",gap:8,transition:"background .2s"}}>
                  {loading
                    ? <><span style={{width:17,height:17,border:"2px solid #fff",
                        borderTop:"2px solid transparent",borderRadius:"50%",
                        animation:"spin .7s linear infinite",display:"inline-block"}}/>
                        Processing with Gemma3…</>
                    : "✨  Enhance with Gemma3"}
                </button>
              )}
            </div>
          )}
        </div>

        {/* Footer */}
        <p style={{textAlign:"center",fontSize:11,color:"#9ca3af",marginTop:20}}>
          100% local · No data leaves your machine · Powered by Ollama + Gemma3:4b
        </p>
      </div>
      <style>{`@keyframes spin{to{transform:rotate(360deg)}}`}</style>
    </div>
  );
}
