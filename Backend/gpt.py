import re
import os
import json
from ollama import Client, ResponseError

from dotenv import load_dotenv
from logstream import log
from typing import Tuple, List, Optional
from utils import ENV_FILE

load_dotenv(ENV_FILE)

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1:8b")
OLLAMA_TIMEOUT = float(os.getenv("OLLAMA_TIMEOUT", "600"))


def _ollama_client() -> Client:
    return Client(host=OLLAMA_BASE_URL, timeout=OLLAMA_TIMEOUT)


def _extract_model_name(model_obj) -> str:
    if hasattr(model_obj, "model") and getattr(model_obj, "model"):
        return str(getattr(model_obj, "model")).strip()
    if hasattr(model_obj, "name") and getattr(model_obj, "name"):
        return str(getattr(model_obj, "name")).strip()
    if isinstance(model_obj, dict):
        return str(model_obj.get("model") or model_obj.get("name") or "").strip()
    return ""


def list_ollama_models() -> Tuple[List[str], str]:
    try:
        response = _ollama_client().list()
    except Exception as err:
        raise RuntimeError(f"Failed to fetch Ollama models: {err}") from err

    models = []
    if hasattr(response, "models") and getattr(response, "models") is not None:
        models = list(getattr(response, "models"))
    elif isinstance(response, dict):
        models = response.get("models") or []

    model_names = [_extract_model_name(m) for m in models]
    model_names = [n for n in model_names if n]
    unique_names = list(dict.fromkeys(model_names))

    if OLLAMA_MODEL and OLLAMA_MODEL in unique_names:
        default_model = OLLAMA_MODEL
    elif unique_names:
        default_model = unique_names[0]
    else:
        default_model = OLLAMA_MODEL or ""

    return unique_names, default_model


def generate_response(prompt: str, ai_model: str) -> str:
    model_name = (ai_model or "").strip() or OLLAMA_MODEL

    try:
        client = _ollama_client()
        try:
            response = client.chat(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                stream=False,
            )
        except ResponseError as err:
            if err.status_code == 404:
                try:
                    response = client.generate(model=model_name, prompt=prompt, stream=False)
                except ResponseError as fallback_err:
                    if fallback_err.status_code == 404 and "not found" in str(fallback_err).lower():
                        available_models, _ = list_ollama_models()
                        available = ", ".join(available_models) if available_models else "none"
                        raise RuntimeError(
                            f"Ollama model '{model_name}' is not installed. Available: {available}. "
                            f"Install with: ollama pull {model_name}"
                        ) from fallback_err
                    raise
            elif err.status_code == 500:
                raise RuntimeError(
                    f"Ollama server error (500). Try restarting Ollama or using a smaller model."
                ) from err
            else:
                raise
    except RuntimeError:
        raise
    except Exception as err:
        raise RuntimeError(f"Failed to connect to Ollama: {err}") from err

    content = ""
    if hasattr(response, "message") and getattr(response, "message") is not None:
        message = getattr(response, "message")
        if hasattr(message, "content") and getattr(message, "content"):
            content = str(getattr(message, "content")).strip()
        elif isinstance(message, dict):
            content = str(message.get("content") or "").strip()

    if not content:
        if hasattr(response, "response") and getattr(response, "response"):
            content = str(getattr(response, "response")).strip()
        elif isinstance(response, dict):
            content = (
                str(response.get("message", {}).get("content") or "")
                or str(response.get("response") or "")
            ).strip()

    if not content:
        raise RuntimeError("Ollama returned an empty response.")

    return content


def _clean_script(response: str, paragraph_number: int) -> Optional[str]:
    response = response.replace("*", "").replace("#", "")
    response = re.sub(r"\[.*?\]", "", response)
    response = re.sub(r"\(.*?\)", "", response)
    paragraphs = response.split("\n\n")
    selected = paragraphs[:paragraph_number]
    final = "\n\n".join(selected)
    log(f"Number of paragraphs used: {len(selected)}", "success")
    return final if final.strip() else None


def generate_script(
    video_subject: str,
    paragraph_number: int,
    ai_model: str,
    voice: str,
    customPrompt: str,
) -> Optional[str]:
    if customPrompt:
        prompt = customPrompt
    else:
        prompt = """
            Generate a script for a short vertical video (YouTube Shorts / Reel).

            The script is to be returned as a string with the specified number of paragraphs.

            Get straight to the point. No intro like "welcome to this video".
            Keep it punchy, engaging, and suitable for a 30-60 second short video.

            YOU MUST NOT INCLUDE ANY TYPE OF MARKDOWN OR FORMATTING IN THE SCRIPT, NEVER USE A TITLE.
            YOU MUST WRITE THE SCRIPT IN THE LANGUAGE SPECIFIED IN [LANGUAGE].
            ONLY RETURN THE RAW CONTENT OF THE SCRIPT. DO NOT INCLUDE "VOICEOVER", "NARRATOR" OR SIMILAR INDICATORS.
        """

    prompt += f"""
    Subject: {video_subject}
    Number of paragraphs: {paragraph_number}
    Language: {voice}
    """

    response = generate_response(prompt, ai_model)
    log(response, "info")

    if not response:
        log("[-] GPT returned an empty response.", "error")
        return None

    return _clean_script(response, paragraph_number)


def generate_story_script(
    video_subject: str,
    paragraph_number: int,
    ai_model: str,
    voice: str,
    customPrompt: str,
) -> Optional[str]:
    """
    Generate a cinematic/narrative story script for a story-style video.
    Suitable for longer storytelling, mini-documentaries, or narrative reels.
    """
    if customPrompt:
        prompt = customPrompt
    else:
        prompt = """
            You are a cinematic storyteller. Write a short narrated story script for a vertical video.

            The story should have a clear beginning, middle, and end.
            Use vivid, descriptive language. Make it emotionally engaging.
            Write as if narrating over cinematic footage — immersive, visual, and evocative.

            Do NOT use markdown, titles, headers, or formatting.
            Do NOT include stage directions, scene descriptions, or speaker labels.
            Write ONLY the narration text that will be spoken aloud.
            Write in a natural, flowing narrative style — like a short film voiceover.

            YOU MUST WRITE IN THE LANGUAGE SPECIFIED IN [LANGUAGE].
        """

    prompt += f"""
    Story subject: {video_subject}
    Number of paragraphs: {paragraph_number}
    Language: {voice}
    """

    response = generate_response(prompt, ai_model)
    log(response, "info")

    if not response:
        log("[-] GPT returned an empty response.", "error")
        return None

    return _clean_script(response, paragraph_number)


def get_search_terms(
    video_subject: str, amount: int, script: str, ai_model: str
) -> List[str]:
    prompt = f"""
    Generate {amount} search terms for stock videos, depending on the subject of a video.
    Subject: {video_subject}

    Return ONLY a JSON array of strings. Each search term should be 1-3 words.
    Always include the main subject.
    Example: ["search term 1", "search term 2", "search term 3"]

    Context (full script):
    {script}
    """

    response = generate_response(prompt, ai_model)
    log(response, "info")

    search_terms = []
    try:
        search_terms = json.loads(response)
        if not isinstance(search_terms, list) or not all(isinstance(t, str) for t in search_terms):
            raise ValueError("Not a list of strings.")
    except (json.JSONDecodeError, ValueError):
        log("[*] GPT returned unformatted response. Attempting to clean...", "warning")
        match = re.search(r"\[[\s\S]*\]", response)
        if match:
            try:
                search_terms = json.loads(match.group())
            except json.JSONDecodeError:
                search_terms = []
        if not search_terms:
            search_terms = re.findall(r'"([^"\\]*(?:\\.[^"\\]*)*)"', response)
            search_terms = [t.strip() for t in search_terms if t.strip()]

    log(f"\nGenerated {len(search_terms)} search terms: {', '.join(search_terms)}", "info")
    return search_terms


def generate_metadata(
    video_subject: str, script: str, ai_model: str
) -> Tuple[str, str, List[str]]:
    title = generate_response(
        f"Generate a catchy SEO-friendly title for a YouTube Shorts video about: {video_subject}. "
        f"Return ONLY the title, no extra text.",
        ai_model,
    ).strip()

    description = generate_response(
        f"Write a brief engaging description for a YouTube Shorts video about: {video_subject}.\n"
        f"Script:\n{script}\nReturn ONLY the description.",
        ai_model,
    ).strip()

    keywords = get_search_terms(video_subject, 6, script, ai_model)

    return title, description, keywords
