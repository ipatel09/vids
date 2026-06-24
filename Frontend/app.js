// ===== DOM REFS =====
const videoSubject = document.getElementById("videoSubject");
const aiModel = document.getElementById("aiModel");
const voice = document.getElementById("voice");
const videoType = document.getElementById("videoType");
const paragraphNumber = document.getElementById("paragraphNumber");
const youtubeToggle = document.getElementById("youtubeUploadToggle");
const useMusicToggle = document.getElementById("useMusicToggle");
const customPrompt = document.getElementById("customPrompt");
const generateButton = document.getElementById("generateButton");
const cancelButton = document.getElementById("cancelButton");
const advancedOptionsToggle = document.getElementById("advancedOptionsToggle");
const advancedPanel = document.getElementById("advancedOptions");
const statusArea = document.getElementById("statusArea");
const colorDot = document.getElementById("colorDot");
const subtitlesColor = document.getElementById("subtitlesColor");
const logViewer = document.getElementById("logViewer");
const logViewerBody = document.getElementById("logViewerBody");
const logClearBtn = document.getElementById("logClearBtn");

const backendHost = window.location.hostname || "localhost";
const backendProtocol = window.location.protocol || "http:";
const API_BASE_URL = `${backendProtocol}//${backendHost}:8080`;

let activeJobId = null;
let pollHandle = null;
let lastEventId = 0;

// ===== API HELPERS =====
async function apiRequest(path, options = {}) {
  const endpoint = path.startsWith("/") ? path : `/${path}`;
  const response = await fetch(`${API_BASE_URL}${endpoint}`, options);
  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.message || `Request failed: ${response.status}`);
  }
  return data;
}

function setModelOptions(models, preferredModel) {
  aiModel.innerHTML = "";
  models.forEach((name) => {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    aiModel.appendChild(opt);
  });
  aiModel.value = models.includes(preferredModel) ? preferredModel : models[0];
}

async function loadOllamaModels() {
  const fallback = localStorage.getItem("aiModelValue") || "llama3.1:8b";
  try {
    const data = await apiRequest("/api/models", { method: "GET" });
    const models = Array.isArray(data.models)
      ? data.models.filter((m) => typeof m === "string" && m.trim())
      : [];
    if (models.length === 0) {
      setModelOptions([fallback], fallback);
      showToast("No Ollama models found. Run: ollama pull llama3.1:8b", "error");
      return;
    }
    const preferred = localStorage.getItem("aiModelValue") || data.default || fallback;
    setModelOptions(models, preferred);
  } catch {
    setModelOptions([fallback], fallback);
    showToast("Could not load Ollama models. Is backend running?", "error");
  }
}

// ===== TOAST =====
function showToast(message, type = "info") {
  const container = document.getElementById("toastContainer");
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `
    <span class="toast-dot"></span>
    <span class="toast-msg">${message}</span>
    <button class="toast-close" aria-label="Close">&times;</button>
  `;
  toast.querySelector(".toast-close").addEventListener("click", () => dismissToast(toast));
  container.appendChild(toast);
  requestAnimationFrame(() => requestAnimationFrame(() => toast.classList.add("show")));
  setTimeout(() => dismissToast(toast), 5000);
}

function dismissToast(toast) {
  toast.classList.remove("show");
  toast.addEventListener("transitionend", () => toast.remove(), { once: true });
}

// ===== COLOR DOT =====
function updateColorDot() {
  if (colorDot && subtitlesColor) colorDot.style.backgroundColor = subtitlesColor.value;
}
updateColorDot();
subtitlesColor.addEventListener("change", updateColorDot);

// ===== ADVANCED TOGGLE =====
advancedOptionsToggle.addEventListener("click", () => {
  advancedOptionsToggle.classList.toggle("open");
  advancedPanel.classList.toggle("open");
});

// ===== LOG STREAM =====
function formatTimestamp(ts) {
  return new Date((ts || Date.now() / 1000) * 1000).toLocaleTimeString("en-GB", { hour12: false });
}

function appendLogEntry(entry) {
  const row = document.createElement("div");
  row.className = "log-entry";
  const time = document.createElement("span");
  time.className = "log-time";
  time.textContent = formatTimestamp(entry.timestamp);
  const msg = document.createElement("span");
  msg.className = `log-msg log-${entry.level || "info"}`;
  msg.textContent = entry.message;
  row.appendChild(time);
  row.appendChild(msg);
  logViewerBody.appendChild(row);
  logViewerBody.scrollTop = logViewerBody.scrollHeight;
}

async function pollJob() {
  if (!activeJobId) return;
  try {
    const eventsResult = await apiRequest(`/api/jobs/${activeJobId}/events?after=${lastEventId}`);
    (eventsResult.events || []).forEach((e) => {
      appendLogEntry({ timestamp: e.timestamp, message: e.message, level: e.level || "info" });
      lastEventId = Math.max(lastEventId, e.id || 0);
    });

    const jobResult = await apiRequest(`/api/jobs/${activeJobId}`);
    const state = jobResult?.job?.state;
    if (state === "completed") {
      showToast("Video generated successfully! Check the output/ folder.", "success");
      stopJobPolling();
      setGeneratingState(false);
    } else if (state === "failed") {
      showToast(jobResult?.job?.errorMessage || "Generation failed.", "error");
      stopJobPolling();
      setGeneratingState(false);
    } else if (state === "cancelled") {
      showToast("Generation cancelled.", "error");
      stopJobPolling();
      setGeneratingState(false);
    }
  } catch {
    // Ignore transient failures
  }
}

function startJobPolling(jobId) {
  stopJobPolling();
  activeJobId = jobId;
  lastEventId = 0;
  logViewer.classList.add("active");
  pollHandle = setInterval(pollJob, 1200);
  pollJob();
}

function stopJobPolling() {
  if (pollHandle) { clearInterval(pollHandle); pollHandle = null; }
}

// ===== GENERATE / CANCEL =====
function setGeneratingState(active) {
  if (active) {
    generateButton.classList.add("hidden");
    cancelButton.classList.remove("hidden");
    statusArea.classList.add("active");
  } else {
    stopJobPolling();
    activeJobId = null;
    generateButton.classList.remove("hidden");
    cancelButton.classList.add("hidden");
    statusArea.classList.remove("active");
    generateButton.disabled = false;
    logViewer.classList.remove("active");
  }
}

function cancelGeneration() {
  const path = activeJobId ? `/api/jobs/${activeJobId}/cancel` : "/api/cancel";
  apiRequest(path, { method: "POST", headers: { "Content-Type": "application/json" } })
    .then((d) => showToast(d.message, "success"))
    .catch(() => showToast("Failed to cancel. Is the server running?", "error"));
}

async function generateVideo() {
  const subject = videoSubject.value.trim();
  if (!subject) {
    showToast("Please enter a video subject.", "error");
    videoSubject.focus();
    return;
  }

  generateButton.disabled = true;
  setGeneratingState(true);
  logViewerBody.innerHTML = "";

  const data = {
    videoSubject: subject,
    aiModel: aiModel.value || "llama3.1:8b",
    voice: voice.value,
    videoType: videoType.value,
    paragraphNumber: paragraphNumber.value,
    automateYoutubeUpload: youtubeToggle.checked,
    automateInstagramUpload: false,
    useMusic: useMusicToggle.checked,
    threads: document.getElementById("threads").value,
    subtitlesPosition: document.getElementById("subtitlesPosition").value,
    customPrompt: customPrompt.value,
    color: subtitlesColor.value,
  };

  try {
    const result = await apiRequest("/api/generate", {
      method: "POST",
      body: JSON.stringify(data),
      headers: { "Content-Type": "application/json" },
    });

    if (result.status === "success" && result.jobId) {
      startJobPolling(result.jobId);
    } else {
      showToast(result.message || "Failed to start generation.", "error");
      setGeneratingState(false);
    }
  } catch {
    showToast("Connection error. Is the backend server running?", "error");
    setGeneratingState(false);
  }
}

generateButton.addEventListener("click", generateVideo);
cancelButton.addEventListener("click", cancelGeneration);

videoSubject.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); generateVideo(); }
});

logClearBtn.addEventListener("click", () => { logViewerBody.innerHTML = ""; });

// ===== PERSISTENCE =====
const toggleIds = ["youtubeUploadToggle", "useMusicToggle"];
const fieldIds = ["voice", "videoType", "paragraphNumber", "customPrompt", "threads", "subtitlesPosition", "subtitlesColor"];

document.addEventListener("DOMContentLoaded", async () => {
  await loadOllamaModels();

  aiModel.addEventListener("change", (e) => localStorage.setItem("aiModelValue", e.target.value));

  toggleIds.forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    const stored = localStorage.getItem(`${id}Value`);
    if (stored !== null) el.checked = stored === "true";
    el.addEventListener("change", (e) => localStorage.setItem(`${id}Value`, e.target.checked));
  });

  fieldIds.forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    const stored = localStorage.getItem(`${id}Value`);
    if (stored) el.value = stored;
    el.addEventListener("change", (e) => localStorage.setItem(`${id}Value`, e.target.value));
  });

  updateColorDot();
});
