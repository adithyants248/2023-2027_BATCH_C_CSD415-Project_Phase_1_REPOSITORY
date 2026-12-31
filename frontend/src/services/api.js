import axios from "axios";

const client = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api",
  timeout: 180000,
});

const inFlight = new Map();

export class ApiError extends Error {
  constructor(message, status = null) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

client.interceptors.request.use((config) => {
  const token = localStorage.getItem("sdai-token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

client.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status ?? null;
    const url = error.config?.url || "";
    let message = "The request could not be completed. Please try again.";

    if (!error.response) {
      message = "The API server could not be reached. Check that FastAPI is running.";
    } else if (status === 401) {
      if (url.endsWith("/auth/login")) {
        message = "The username or password was not accepted.";
      } else {
        message = "Your session has expired. Please sign in again.";
        localStorage.removeItem("sdai-token");
        window.dispatchEvent(new Event("sdai:auth-expired"));
      }
    } else if (status === 413) {
      message = "This video is too large. Choose a video up to 100 MB.";
    } else if (status === 415) {
      message = "This video format is not supported. Choose MP4, AVI, MOV, WebM, or MKV.";
    } else if (status === 422) {
      message = error.response?.data?.detail || "Some submitted data was invalid. Review it and try again.";
    } else if (status >= 500) {
      message = "The API encountered a problem. Please try again shortly.";
    }

    return Promise.reject(new ApiError(message, status));
  },
);

async function singleFlight(key, request) {
  if (inFlight.has(key)) return inFlight.get(key);
  const pending = request();
  inFlight.set(key, pending);
  try {
    return await pending;
  } finally {
    inFlight.delete(key);
  }
}

export const api = {
  async login(username, password) {
    return (await client.post("/auth/login", { username, password })).data;
  },
  me() {
    return singleFlight("auth:me", async () => (await client.get("/auth/me")).data);
  },
  alerts(filters = {}) {
    const key = `alerts:list:${JSON.stringify(filters)}`;
    return singleFlight(key, async () => (await client.get("/alerts", { params: filters })).data);
  },
  settings() {
    return singleFlight("settings:get", async () => (await client.get("/settings")).data);
  },
  async saveSettings(settings) {
    return (await client.put("/settings", settings)).data;
  },
  async analyze(payload) {
    return (await client.post("/analysis/predict", payload)).data;
  },
  async analyzeUpload(file, onUploadProgress) {
    const form = new FormData();
    form.append("file", file);
    return (await client.post("/analysis/upload", form, {
      onUploadProgress: (event) => {
        if (event.total) onUploadProgress?.(Math.round((event.loaded * 100) / event.total));
      },
    })).data;
  },
  monitoringStatus() {
    return client.get("/monitoring/status").then((response) => response.data);
  },
  startMonitoring() {
    return client.post("/monitoring/sessions").then((response) => response.data);
  },
  stopMonitoring(sessionId) {
    return client.delete(`/monitoring/sessions/${encodeURIComponent(sessionId)}`).then((response) => response.data);
  },
  async sendCameraFrame(frameBlob, signal, sessionId, timestampSeconds) {
    return (await client.post("/monitoring/frame", frameBlob, {
      headers: {
        "Content-Type": "image/jpeg",
        "X-Monitoring-Session-Id": sessionId,
        "X-Frame-Timestamp": String(timestampSeconds),
      },
      timeout: 10000,
      signal,
    })).data;
  },
  analysisHistory({ limit = 50, offset = 0 } = {}) {
    const params = { limit, offset };
    return singleFlight(`analysis:history:${limit}:${offset}`, async () => (await client.get("/analysis/history", { params })).data);
  },
  analysisSummary({ start, end } = {}) {
    const params = { start, end };
    return singleFlight(`analysis:summary:${start || "utc"}:${end || "day"}`, async () => (await client.get("/analysis/summary", { params })).data);
  },
};
