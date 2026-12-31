import { useEffect, useRef, useState } from "react";
import { Upload, Play, AlertTriangle, CheckCircle2, LoaderCircle, FileVideo2, X } from "lucide-react";
import { api } from "../services/api";

const demos = [
  { name: "Walking.mp4", label: "Normal", score: 0.08, kind: "walk" },
  { name: "Sitting.mp4", label: "Normal", score: 0.11, kind: "sit" },
  { name: "Falling.mp4", label: "Fall", score: 0.92, kind: "fall" },
  { name: "Lying_down.mp4", label: "Normal", score: 0.14, kind: "lie" },
];
const maxUploadBytes = 100 * 1024 * 1024;
const allowedExtensions = new Set(["mp4", "avi", "webm", "mov", "mkv"]);
const allowedMimeTypes = new Set(["video/mp4", "video/avi", "video/x-msvideo", "video/webm", "video/quicktime", "video/x-matroska"]);

function validateVideo(file) {
  const extension = file.name.split(".").pop()?.toLowerCase();
  if (!allowedExtensions.has(extension) || (file.type && !allowedMimeTypes.has(file.type))) {
    return "Choose a supported MP4, AVI, MOV, WebM, or MKV video.";
  }
  if (file.size > maxUploadBytes) return "This video is too large. Choose a video up to 100 MB.";
  if (file.size === 0) return "The selected video is empty. Choose another file.";
  return "";
}

export default function VideoAnalysisPage() {
  const [selected, setSelected] = useState(demos[2]);
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [error, setError] = useState("");
  const input = useRef(null);
  const [previewUrl, setPreviewUrl] = useState("");

  useEffect(() => {
    if (!file) { setPreviewUrl(""); return undefined; }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function chooseFile(event) {
    const nextFile = event.target.files?.[0] || null;
    event.target.value = "";
    setResult(null);
    setError("");
    if (!nextFile) return;
    const validationError = validateVideo(nextFile);
    if (validationError) {
      setFile(null);
      setError(validationError);
      return;
    }
    setFile(nextFile);
  }

  async function analyze() {
    if (busy) return;
    setBusy(true);
    setResult(null);
    setError("");
    setUploadProgress(0);
    try {
      const prediction = file
        ? await api.analyzeUpload(file, setUploadProgress)
        : await api.analyze({ source: selected.name, scenario: selected.kind });
      setResult(prediction);
    } catch (requestError) {
      setError(requestError.message || "Analysis failed. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return <>
    <div className="page-heading"><div><h1>Video Analysis</h1><p>Run local GuardianEye inference on uploaded videos or preview mock demonstrations</p></div></div>
    {error && <div className="inline-error" role="alert">{error}</div>}
    <section className="video-workspace panel">
      <div className="video-tabs">
        <button className={!file ? "tab active" : "tab"} disabled={busy} onClick={() => { setFile(null); setResult(null); setError(""); }}><Play size={17} /> Preloaded Videos</button>
        <button className={file ? "tab active" : "tab"} disabled={busy} onClick={() => input.current?.click()}><Upload size={17} /> Upload Video</button>
        <input ref={input} type="file" accept=".mp4,.avi,.webm,.mov,.mkv,video/*" hidden onChange={chooseFile} />
      </div>
      <div className="analysis-grid">
        <div className="demo-list">
          {file ? <div className="demo-item selected"><span className="demo-thumb"><FileVideo2 /></span><span><b>{file.name}</b><small>{(file.size / (1024 * 1024)).toFixed(1)} MB · ready to decode</small></span><button className="icon-button" disabled={busy} aria-label="Remove selected video" onClick={() => { setFile(null); setResult(null); }}><X size={16} /></button></div> : demos.map((demo) => <button className={`demo-item ${selected.name === demo.name ? "selected" : ""}`} key={demo.name} disabled={busy} onClick={() => { setSelected(demo); setResult(null); setError(""); }}>
            <span className={`demo-thumb ${demo.kind}`}><span className="mini-person" /></span>
            <span><b>{demo.name}</b><small className={demo.label === "Fall" ? "fall-text" : ""}>({demo.label} · mock scenario)</small></span>
            <span className="play-round"><Play size={15} /></span>
          </button>)}
          <button className="primary-button analyze-button" disabled={busy} onClick={analyze}>{busy ? <LoaderCircle className="spin" size={17} /> : <Play size={16} />}{busy ? (file && uploadProgress < 100 ? `Uploading ${uploadProgress}%` : "Running local AI analysis…") : file ? "Upload and Analyze with AI" : "Run Mock Scenario"}</button>
        </div>
        <div className="video-result">
          <div className="preview-frame">
            {file && previewUrl ? <video className="uploaded-preview" src={previewUrl} controls playsInline /> : <div className={`scene scene-${selected.kind}`}>
              <div className="room-door" /><div className="room-wall" /><div className="person-shape"><span className="head" /><span className="torso" /><span className="arm" /><span className="leg" /></div>
              <div className="skeleton-overlay"><i /><i /><i /><i /><i /><i /></div><span className="preview-label">ILLUSTRATED MOCK SCENARIO</span>
            </div>}
            {!file && <div className="video-controls"><button aria-label="Run selected mock scenario" onClick={analyze} disabled={busy}><Play size={17} /></button><span>Mock scenario</span><div className="scrub"><i /></div><span>—</span></div>}
          </div>
          {result ? <div className={`prediction-banner ${result.label === "Fall" ? "prediction-fall" : result.label === "Uncertain" ? "prediction-uncertain" : "prediction-normal"}`}>
            <span>{result.label === "Fall" || result.label === "Uncertain" ? <AlertTriangle size={19} /> : <CheckCircle2 size={19} />}{result.label === "Fall" ? "Fall Detected" : result.label === "Uncertain" ? "Uncertain" : "Normal Activity"}</span>
            <b>{result.confidence == null ? "No valid model score" : `${result.prediction_type === "mock" ? "Mock confidence" : "Peak GRU model score"}: ${Number(result.confidence).toFixed(2)}`}</b>
          </div> : <div className="prediction-banner prediction-normal"><span><CheckCircle2 size={19} />Ready to analyze</span><b>{file ? "Video will be sent to the local API" : "Choose a mock scenario"}</b></div>}
          {result && <p className="result-note">{result.prediction_type === "mock" ? `Mock demonstration (${result.model}). ` : `Real local inference (${result.model}). `}{result.note}</p>}
          {file && busy && <progress className="upload-progress" max="100" value={uploadProgress} aria-label="Video upload progress" />}
          {result?.processing && <section className="processing-result" aria-live="polite">
            <h3>Video processing complete</h3>
            <div className="video-metadata">
              <span><b>Resolution</b>{result.processing.metadata.width ?? "?"} × {result.processing.metadata.height ?? "?"}</span>
              <span><b>Frame rate</b>{result.processing.metadata.fps ?? "Unknown"} FPS</span>
              <span><b>Duration</b>{result.processing.metadata.duration_seconds ?? "Unknown"} s</span>
              <span><b>Total frames</b>{result.processing.metadata.total_frames ?? "Unknown"}</span>
              <span><b>Extracted</b>{result.processing.extracted_frame_count}</span>
              <span><b>Decode time</b>{result.processing.processing_duration_seconds} s</span>
            </div>
            <div className="extracted-frames">{result.processing.frames.map((frame) => <figure key={frame.frame_index}>
              <img src={frame.preview_data_url} alt={`Extracted frame ${frame.frame_index} at ${frame.timestamp_seconds} seconds`} />
              <figcaption>Frame {frame.frame_index} · {frame.timestamp_seconds}s</figcaption>
            </figure>)}</div>
            {result.processing.errors.map((processingError) => <p className="inline-error" key={processingError}>{processingError}</p>)}
            <p className="result-note">These frames are representative previews. AI inference samples the original video separately at the model’s temporal rate.</p>
          </section>}
        </div>
      </div>
    </section>
  </>;
}
