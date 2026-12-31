import { useCallback, useEffect, useRef, useState } from "react";
import { Camera, RotateCcw, ShieldAlert, Square } from "lucide-react";
import { api } from "../services/api";
import "./LiveMonitoringPage.css";
import "./LiveMonitoringAi.css";

const frameIntervalMs = Math.max(62.5, Number(import.meta.env.VITE_LIVE_FRAME_INTERVAL_MS) || 62.5);
const maxFrameEdge = 640;
const initialAIStatus = { status: "initializing", detail: "Checking local AI models" };

function cameraErrorMessage(error) {
  switch (error?.name) {
    case "NotAllowedError":
    case "PermissionDeniedError":
    case "SecurityError":
      return "Camera permission was denied or blocked. Allow camera access in your browser settings and try again.";
    case "NotFoundError":
    case "DevicesNotFoundError":
      return "No camera was found. Connect a camera and try again.";
    case "NotReadableError":
    case "TrackStartError":
      return "The camera is unavailable or being used by another application.";
    case "OverconstrainedError":
      return "The selected camera does not support the requested video settings.";
    default:
      return "The camera could not be started. Check browser permissions and camera availability.";
  }
}

function canvasFrame(video) {
  const scale = Math.min(1, maxFrameEdge / Math.max(video.videoWidth, video.videoHeight));
  const canvas = document.createElement("canvas");
  canvas.width = Math.max(1, Math.round(video.videoWidth * scale));
  canvas.height = Math.max(1, Math.round(video.videoHeight * scale));
  const context = canvas.getContext("2d", { alpha: false });
  if (!context) return Promise.reject(new Error("The browser could not prepare a camera frame."));
  context.drawImage(video, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => {
      if (blob) resolve(blob);
      else reject(new Error("The browser could not encode a camera frame."));
    }, "image/jpeg", 0.72);
  });
}

function sourceFrameToken(video) {
  const quality = video.getVideoPlaybackQuality?.();
  if (Number.isFinite(quality?.totalVideoFrames)) return `frame:${quality.totalVideoFrames}`;
  if (Number.isFinite(video.currentTime)) return `time:${video.currentTime}`;
  return null;
}

function activityLabel(status) {
  return ({
    initializing: "Initializing AI models",
    collecting_pose_sequence: "Collecting pose sequence",
    insufficient_temporal_data: "Insufficient temporal data",
    normal_activity: "Normal activity",
    potential_fall: "Potential fall",
    fall_confirmed: "Fall confirmed",
    inference_unavailable: "Inference unavailable",
  })[status] || "Waiting for AI result";
}

function SkeletonOverlay({ pose }) {
  if (!pose?.person_detected || !pose.keypoints || !pose.frame_width || !pose.frame_height) return null;
  const points = pose.keypoints;
  return (
    <svg
      className="pose-skeleton"
      viewBox={`0 0 ${pose.frame_width} ${pose.frame_height}`}
      preserveAspectRatio="xMidYMid slice"
      aria-label="GuardianEye detected pose skeleton"
    >
      <g stroke="#28e66c" strokeWidth="3" fill="none" vectorEffect="non-scaling-stroke">
        {(pose.skeleton_edges || []).map(([a, b]) => {
          const first = points[a];
          const second = points[b];
          if (!first || !second) return null;
          return <line key={`${a}-${b}`} x1={first[0] * pose.frame_width} y1={first[1] * pose.frame_height} x2={second[0] * pose.frame_width} y2={second[1] * pose.frame_height} />;
        })}
      </g>
      <g fill="#7dff9d" stroke="#075a2b" strokeWidth="1.5" vectorEffect="non-scaling-stroke">
        {points.map((point, index) => point && (
          <circle key={index} cx={point[0] * pose.frame_width} cy={point[1] * pose.frame_height} r="4" />
        ))}
      </g>
    </svg>
  );
}

export default function LiveMonitoringPage() {
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const mountedRef = useRef(false);
  const startingRef = useRef(false);
  const monitoringRef = useRef(false);
  const timerRef = useRef(null);
  const requestRef = useRef(null);
  const sessionRef = useRef(null);
  const sessionStartedAtRef = useRef(0);
  const lastSourceFrameRef = useRef(null);
  const frameCountRef = useRef(0);
  const captureFrameBaseRef = useRef(null);
  const lastCameraFrameNumberRef = useRef(null);
  const unsentCameraFramesRef = useRef(0);
  const transmissionFailuresRef = useRef(0);
  const [cameraState, setCameraState] = useState("idle");
  const [transmissionState, setTransmissionState] = useState("idle");
  const [frameCount, setFrameCount] = useState(0);
  const [lastFrameAt, setLastFrameAt] = useState("");
  const [error, setError] = useState("");
  const [transmissionError, setTransmissionError] = useState("");
  const [aiStatus, setAIStatus] = useState(initialAIStatus);
  const [inference, setInference] = useState(null);

  const stopRemoteSession = useCallback((sessionId) => {
    if (sessionId) api.stopMonitoring(sessionId).catch(() => {});
  }, []);

  const stopCamera = useCallback(() => {
    monitoringRef.current = false;
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = null;
    requestRef.current?.abort();
    requestRef.current = null;
    const sessionId = sessionRef.current;
    sessionRef.current = null;
    if (localStorage.getItem("sdai-monitor-session-id") === sessionId) localStorage.removeItem("sdai-monitor-session-id");
    stopRemoteSession(sessionId);
    const stream = streamRef.current;
    stream?.getTracks().forEach((track) => {
      track.onended = null;
      track.stop();
    });
    streamRef.current = null;
    if (mountedRef.current) {
      setCameraState("idle");
      setTransmissionState("idle");
      setInference(null);
    }
  }, [stopRemoteSession]);

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      monitoringRef.current = false;
      if (timerRef.current) clearTimeout(timerRef.current);
      requestRef.current?.abort();
      stopRemoteSession(sessionRef.current);
      if (localStorage.getItem("sdai-monitor-session-id") === sessionRef.current) localStorage.removeItem("sdai-monitor-session-id");
      sessionRef.current = null;
      streamRef.current?.getTracks().forEach((track) => {
        track.onended = null;
        track.stop();
      });
      streamRef.current = null;
    };
  }, [stopRemoteSession]);

  useEffect(() => {
    let cancelled = false;
    let timer;
    const poll = async () => {
      try {
        const status = await api.monitoringStatus();
        if (cancelled) return;
        setAIStatus(status);
        timer = window.setTimeout(poll, status.status === "ready" ? 10000 : 1500);
      } catch (statusError) {
        if (cancelled) return;
        setAIStatus({ status: "unavailable", detail: statusError.message || "Local AI service is unavailable" });
        timer = window.setTimeout(poll, 3000);
      }
    };
    poll();
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, []);

  useEffect(() => {
    const stream = streamRef.current;
    const video = videoRef.current;
    if (cameraState !== "active" || !stream || !video) return undefined;

    let cancelled = false;
    video.srcObject = stream;
    const transmit = async () => {
      if (cancelled || !monitoringRef.current || !sessionRef.current) return;
      let controller;
      const captureStartedAt = performance.now();
      let retry = false;
      try {
        if (video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA || !video.videoWidth || !video.videoHeight) {
          throw new Error("Waiting for the camera to provide a frame.");
        }
        const sourceToken = sourceFrameToken(video);
        if (sourceToken !== null && sourceToken === lastSourceFrameRef.current) return;
        lastSourceFrameRef.current = sourceToken;
        const captureQualityNow = video.getVideoPlaybackQuality?.();
        if (Number.isFinite(captureQualityNow?.totalVideoFrames)) {
          const currentFrameNumber = captureQualityNow.totalVideoFrames;
          if (lastCameraFrameNumberRef.current !== null) {
            unsentCameraFramesRef.current += Math.max(0, currentFrameNumber - lastCameraFrameNumberRef.current - 1);
          }
          lastCameraFrameNumberRef.current = currentFrameNumber;
        }
        const frameTimestamp = (captureStartedAt - sessionStartedAtRef.current) / 1000;
        const frame = await canvasFrame(video);
        if (cancelled || !monitoringRef.current || !sessionRef.current) return;
        controller = new AbortController();
        requestRef.current = controller;
        setTransmissionState("sending");
        const result = await api.sendCameraFrame(frame, controller.signal, sessionRef.current, frameTimestamp);
        if (cancelled || !monitoringRef.current) return;
        frameCountRef.current += 1;
        setFrameCount(frameCountRef.current);
        setLastFrameAt(new Date().toLocaleTimeString());
        setTransmissionState("connected");
        setTransmissionError("");
        const captureQuality = video.getVideoPlaybackQuality?.();
        if (Number.isFinite(captureQuality?.totalVideoFrames) && captureFrameBaseRef.current === null) {
          captureFrameBaseRef.current = { frames: captureQuality.totalVideoFrames, at: performance.now() };
        }
        const captureBase = captureFrameBaseRef.current;
        const elapsedSeconds = Math.max(0.001, (performance.now() - sessionStartedAtRef.current) / 1000);
        setInference({
          ...result,
          browser_end_to_end_ms: Number((performance.now() - captureStartedAt).toFixed(1)),
          frames_transmitted_per_second: Number((frameCountRef.current / elapsedSeconds).toFixed(2)),
          camera_frames_not_transmitted: unsentCameraFramesRef.current,
          browser_dropped_video_frames: Number.isFinite(captureQuality?.droppedVideoFrames) ? captureQuality.droppedVideoFrames : null,
          frame_transmission_failures: transmissionFailuresRef.current,
          camera_capture_fps: captureBase && Number.isFinite(captureQuality?.totalVideoFrames)
            ? Number(((captureQuality.totalVideoFrames - captureBase.frames) / Math.max(0.001, (performance.now() - captureBase.at) / 1000)).toFixed(2))
            : null,
        });
        setAIStatus((current) => current.status === "ready" ? current : { status: "ready", detail: "Local YOLO and GRU are responding" });
      } catch (frameError) {
        if (cancelled || !monitoringRef.current || frameError?.name === "CanceledError" || frameError?.name === "AbortError") return;
        retry = true;
        transmissionFailuresRef.current += 1;
        setTransmissionState("error");
        setTransmissionError(frameError.message || "AI frame processing failed. Retrying shortly.");
        if (!frameError.status || frameError.status >= 500) {
          setAIStatus({ status: "unavailable", detail: frameError.message || "Local AI service is unavailable" });
        }
      } finally {
        if (requestRef.current === controller) requestRef.current = null;
        if (!cancelled && monitoringRef.current) {
          const elapsed = performance.now() - captureStartedAt;
          const delay = retry ? 1000 : Math.max(0, frameIntervalMs - elapsed);
          timerRef.current = setTimeout(transmit, delay);
        }
      }
    };

    video.play().then(() => {
      if (!cancelled) {
        monitoringRef.current = true;
        setTransmissionState("starting");
        transmit();
      }
    }).catch(() => {
      if (!cancelled) {
        setError("The camera stream was opened but the preview could not start. Try again.");
        stopCamera();
      }
    });

    return () => {
      cancelled = true;
      monitoringRef.current = false;
      if (timerRef.current) clearTimeout(timerRef.current);
      timerRef.current = null;
      requestRef.current?.abort();
      requestRef.current = null;
      video.pause();
      if (video.srcObject === stream) video.srcObject = null;
    };
  }, [cameraState, stopCamera]);

  async function startCamera() {
    if (startingRef.current || streamRef.current || cameraState === "active") return;
    setError("");
    setTransmissionError("");
    setTransmissionState("starting");
    setInference(null);
    frameCountRef.current = 0;
    setFrameCount(0);
    setLastFrameAt("");
    startingRef.current = true;
    setCameraState("requesting");
    let stream;
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw new DOMException("Camera API unavailable", "NotFoundError");
      stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
      if (!mountedRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        return;
      }
    } catch (cameraError) {
      if (mountedRef.current) {
        setCameraState("idle");
        setTransmissionState("idle");
        setError(cameraErrorMessage(cameraError));
      }
      startingRef.current = false;
      return;
    }

    try {
      const session = await api.startMonitoring();
      if (!mountedRef.current) {
        stream.getTracks().forEach((track) => track.stop());
        api.stopMonitoring(session.session_id).catch(() => {});
        return;
      }
      sessionRef.current = session.session_id;
      localStorage.setItem("sdai-monitor-session-id", session.session_id);
      sessionStartedAtRef.current = performance.now();
      lastSourceFrameRef.current = null;
      captureFrameBaseRef.current = null;
      lastCameraFrameNumberRef.current = null;
      unsentCameraFramesRef.current = 0;
      transmissionFailuresRef.current = 0;
      streamRef.current = stream;
      stream.getVideoTracks().forEach((track) => {
        track.onended = () => {
          if (streamRef.current !== stream) return;
          stopCamera();
          setError("The camera stopped unexpectedly. Check the device and start again.");
        };
      });
      setAIStatus((current) => ({ ...current, status: "ready", detail: "GuardianEye hybrid session is ready; each result reports active branches" }));
      setCameraState("active");
    } catch (serviceError) {
      stream.getTracks().forEach((track) => track.stop());
      setCameraState("idle");
      setTransmissionState("error");
      setAIStatus({ status: "unavailable", detail: serviceError.message || "Local AI inference could not start" });
      setError(`AI monitoring could not start: ${serviceError.message || "Local inference is unavailable"}`);
    } finally {
      startingRef.current = false;
    }
  }

  function reset() {
    stopCamera();
    setError("");
    setTransmissionError("");
    frameCountRef.current = 0;
    setFrameCount(0);
    setLastFrameAt("");
  }

  const active = cameraState === "active";
  const requesting = cameraState === "requesting";
  const aiReady = aiStatus.status === "ready";
  const activity = inference
    ? activityLabel(inference.activity_status)
    : active
      ? activityLabel(aiReady ? "collecting_pose_sequence" : "initializing")
      : "Monitoring stopped";
  const transmissionLabel = transmissionState === "connected"
    ? "AI processed the latest frame"
    : transmissionState === "sending"
      ? "Sending frame to local AI"
      : transmissionState === "error"
        ? "AI service unavailable · retrying"
        : transmissionState === "starting"
          ? "Starting authenticated session"
          : "Frame transmission stopped";

  return <>
    <div className="page-heading">
      <div><h1>Live Monitoring</h1><p>Local YOLO pose, Skeleton GRU and CNN-LSTM with explicit branch reporting</p></div>
      <span className={active ? "live-pill recording" : "live-pill"}><i />{requesting ? "Requesting camera" : active ? "Monitoring active" : "Monitoring stopped"}</span>
    </div>
    <section className="panel live-panel">
      <div className="camera-select">
        <label htmlFor="camera-choice">Select Camera:</label>
        <select id="camera-choice" disabled={requesting || active}><option>Default browser camera</option></select>
        <span className="frame-rate-note">Target {Math.round(1000 / frameIntervalMs)} FPS · actual cadence checked</span>
      </div>
      {error && <div className="inline-error" role="alert">{error}</div>}
      <div className="monitor-layout">
        <div className="camera-view">
          {active ? <>
            <video ref={videoRef} autoPlay muted playsInline />
            <div className="live-tag"><i /> LIVE</div>
            <SkeletonOverlay pose={inference?.pose} />
          </> : <div className="camera-idle"><Camera size={48} /><strong>{requesting ? "Waiting for camera permission…" : "Camera preview"}</strong><span>{requesting ? "Allow access in your browser prompt" : "Start monitoring to request camera access"}</span></div>}
        </div>
        <aside className="monitor-status">
          <h3>Current Status</h3>
          <div className={active ? "status-chip safe" : "status-chip idle"}><Camera size={17} />{active ? "Camera preview active" : "Camera stopped"}</div>
          <div className={`frame-transmission ${transmissionState === "error" ? "failed" : transmissionState}`}><span className="transmission-dot" />{transmissionLabel}</div>
          <div className="frame-stats"><span>Frames processed<strong>{frameCount}</strong></span><span>Last result<strong>{lastFrameAt || "—"}</strong></span></div>
          {transmissionError && <div className="transmission-error" role="status">{transmissionError}</div>}
          <div className="confidence-heading"><strong>AI model status</strong><b>{aiReady ? "Ready · CPU" : aiStatus.status === "initializing" ? "Initializing" : "Unavailable"}</b></div>
          {!aiReady && <div className="transmission-error" role="status">{aiStatus.detail || "The local inference process is not ready."}</div>}
          <div className="confidence-heading"><strong>Pose detection</strong><b>{inference?.pose_status === "person_detected" ? `${inference.pose.person_count} person detected` : inference ? "No person detected" : "Waiting for frame"}</b></div>
          <div className={`confidence-heading ${inference?.activity_status === "fall_confirmed" ? "fall-status" : ""}`}><strong>Fall detection</strong><b>{activity}</b></div>
          {inference && <div className="score-readout">
            <span>Pose GRU: {inference.fall_score == null ? "warming up" : `${(inference.fall_score * 100).toFixed(1)}%`}</span>
            <span>CNN-LSTM: {inference.video_score == null ? (inference.video_branch_status || "warming up") : `${(inference.video_score * 100).toFixed(1)}%`}</span>
            <span>Decision: {inference.fused_score == null ? "no current score" : `${(inference.fused_score * 100).toFixed(1)}% · ${inference.fusion_method}`}</span>
            <small>Branches: {(inference.contributing_branches || []).join(" + ") || "none"} · camera {inference.camera_capture_fps ?? "—"} FPS · sent {inference.frames_transmitted_per_second ?? "—"} FPS · backend {inference.backend_receive_fps ?? "—"} FPS ({inference.backend_received_frames ?? "—"} frames) · worker input {inference.observed_fps ?? "—"} FPS · AI capacity {inference.inference_fps ?? "—"} FPS · source frames skipped {inference.camera_frames_not_transmitted ?? "—"} · browser dropped {inference.browser_dropped_video_frames ?? "—"} · failed requests {inference.frame_transmission_failures ?? "—"} · pose {inference.pose_inference_ms ?? "—"} ms · CNN {inference.video_inference_ms ?? "—"} ms · round trip {inference.browser_end_to_end_ms ?? "—"} ms · last gap {inference.last_gap_seconds ?? "—"} s</small>
          </div>}
          {inference && inference.activity_status === "insufficient_temporal_data" && (
            <div className="monitor-disclaimer">The incoming frame cadence does not match the model sequence timing. The temporal window was reset; no fall score is being reported.</div>
          )}
          {inference?.activity_status === "fall_confirmed" && (
            <div className="confirmed-fall" role="alert"><ShieldAlert size={17} /><span>GuardianEye confirmed a temporally persistent fall candidate. {inference.persistence_status === "saved" ? "The event was saved to Alert History." : inference.persistence_status === "saved_without_alert_history" ? "The analysis was saved; Alert History is disabled in Settings." : inference.persistence_status === "database_unavailable" ? "The database could not save this event; monitoring is still active." : "Checking event persistence."}</span></div>
          )}
          <div className="monitor-disclaimer"><ShieldAlert size={16} /> Model scores are prototype outputs, not clinically validated diagnoses. Confirmation requires temporal verification; a single frame cannot create a confirmed fall.</div>
        </aside>
      </div>
      <div className="monitor-actions">
        {active ? <button className="danger-button" onClick={stopCamera}><Square size={16} /> Stop Monitoring</button> : <button className="primary-button" onClick={startCamera} disabled={requesting}><Camera size={17} />{requesting ? "Requesting Camera…" : "Start Monitoring"}</button>}
        <button className="secondary-button" onClick={reset} disabled={requesting}><RotateCcw size={16} /> Reset</button>
      </div>
    </section>
  </>;
}
