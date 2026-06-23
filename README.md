# MoneyPrinter

Automated AI video generator for YouTube Shorts. Enter a topic, get a complete 9:16 vertical video with AI script, stock footage, voiceover, and subtitles.

Uses **Ollama** for local AI, **gTTS** for voice (free), and **Pexels** for stock footage. Everything runs locally—no external AI API costs.

---

## Quick Setup (5 mins)

### 1. Prerequisites

Install these first:
- **Python** `>=3.11` — [python.org](https://www.python.org/)
- **uv** — `curl -LsSf https://astral.sh/uv/install.sh | sh`
- **FFmpeg** — `brew install ffmpeg` (macOS) or `apt install ffmpeg` (Linux)
- **ImageMagick** — `brew install imagemagick`
- **Ollama** — [ollama.com](https://ollama.com/)

Verify:
```bash
python3 --version   # >= 3.11
ffmpeg -version     # should show version
magick -version     # ImageMagick version
ollama --version    # Ollama version
```

### 2. Clone & Install

```bash
git clone <your-repo-url>
cd MoneyPrinter
uv sync
```

### 3. Get Pexels API Key

1. Go to [pexels.com/api](https://www.pexels.com/api/)
2. Sign up and copy your API key
3. Create `.env`:
   ```bash
   cp .env.example .env
   ```
4. Edit `.env` and paste:
   ```
   PEXELS_API_KEY="your-api-key-here"
   ```

### 4. Start Ollama Model

```bash
ollama serve
# In another terminal:
ollama pull llama3.1:8b
```

---

## Run It

Open **3 terminals** and run these commands:

**Terminal 1 — Backend API:**
```bash
uv run python Backend/main.py
```
(API runs on `http://localhost:8080`)

**Terminal 2 — Worker:**
```bash
uv run python Backend/worker.py
```

**Terminal 3 — Frontend:**
```bash
python3 -m http.server 3000 --directory Frontend
```

Then open your browser: **`http://localhost:3000`**

---

## How to Use

1. Enter a **video topic** (e.g., "Top 5 productivity hacks")
2. Click **Advanced Options** to pick Ollama model and voice
3. Choose **voice language** (English, Hindi, Tamil, etc.)
4. Click **Generate** 
5. Wait for video to process
6. Find your video as `output.mp4` in the project root

---

## Available Voices

- English (US): `en`
- English (India): `en-in`
- Hindi: `hi`
- Bengali: `bn`
- Tamil: `ta`
- Telugu: `te`
- And more...

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `ModuleNotFoundError` | Run `uv sync` again |
| `PEXELS_API_KEY missing` | Set it in `.env` file |
| ImageMagick not found | Install with `brew install imagemagick` |
| Ollama models don't load | Make sure `ollama serve` is running |
| Port 8080 already in use | Change port in `Backend/main.py` |

---

## What It Does

```
Input (topic) → AI Script Generation (Ollama)
              → Stock Video Search (Pexels)
              → Voice Generation (gTTS)
              → Subtitle Creation
              → Video Composition
              → Output: output.mp4
```


