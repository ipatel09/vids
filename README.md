# MoneyPrinter 💸

Enter a topic → get a complete AI-generated vertical video (Shorts or Story style), with script, stock footage, voiceover, and subtitles. Optional auto-upload to YouTube.

100% free. Runs locally. No paid APIs.

---

## What It Does

```
Topic → AI Script (Ollama) → Stock Footage (Pexels) → Voiceover (gTTS) → Subtitles → output.mp4
                                                                              ↓
                                                                    YouTube (optional, free OAuth)
```

**Two video modes:**
- **Shorts** — Punchy 30–60s content, straight to the point
- **Story** — Cinematic narrative, 60–90s with storytelling structure

---

## Setup (5 minutes)

### 1. Install Prerequisites

```bash
brew install ffmpeg imagemagick   # macOS
# or: apt install ffmpeg imagemagick  (Linux)
```

Also install:
- **Python ≥ 3.11** — [python.org](https://www.python.org/)
- **uv** — `curl -LsSf https://astral.sh/uv/install.sh | sh`
- **Ollama** — [ollama.com](https://ollama.com/)

### 2. Clone & Install

```bash
git clone <your-repo-url>
cd MoneyPrinter
uv sync
```

### 3. Configure

```bash
cp .env.example .env
```

Edit `.env` and set your Pexels API key:
```
PEXELS_API_KEY="your-key-here"
```

Get a free key at [pexels.com/api](https://www.pexels.com/api/).

### 4. Pull an Ollama Model

```bash
ollama serve
# In another terminal:
ollama pull llama3.2:3b
```

---

## Run

Open **3 terminals**:

```bash
# Terminal 1 — Backend API
uv run python Backend/main.py

# Terminal 2 — Worker (processes video jobs)
uv run python Backend/worker.py

# Terminal 3 — Frontend
python3 -m http.server 3000 --directory Frontend
```

Open: **http://localhost:3000**

---

## YouTube Auto-Upload (Optional, Free)

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project → Enable **YouTube Data API v3**
3. Create OAuth 2.0 credentials → Download as `client_secret.json`
4. Place `client_secret.json` in the `Backend/` folder
5. Enable the **Upload to YouTube** toggle in the UI

First run will open a browser for authorization. Token saved to `Backend/youtube_token.json` — you won't need to re-authorize.

Videos upload as **private** by default.

---

## Voices

| Code | Language |
|------|----------|
| `en` | English (US) |
| `en-in` | English (India) |
| `hi` | Hindi |
| `bn` | Bengali |
| `ta` | Tamil |
| `te` | Telugu |
| `mr` | Marathi |
| `gu` | Gujarati |
| `kn` | Kannada |
| `ml` | Malayalam |
| `pa` | Punjabi |

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `ModuleNotFoundError` | Run `uv sync` |
| `PEXELS_API_KEY missing` | Set it in `.env` |
| ImageMagick not found | `brew install imagemagick` |
| Ollama not responding | Run `ollama serve` |
| Port 8080 in use | Change port in `Backend/main.py` |
| YouTube upload fails | Ensure `Backend/client_secret.json` exists |

---

## Output

Generated videos are saved to the `output/` folder as `output.mp4`.
