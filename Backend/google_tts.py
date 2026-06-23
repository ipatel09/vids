# author: MoneyPrinter
# date: 2026-06-16
# topic: gTTS (Google Text-to-Speech) TTS engine
# version: 1.0
# description: Free, India-available TTS using Google Translate

import os
import tempfile
from gtts import gTTS
from typing import List

from logstream import log

# gTTS language code mapping for India-relevant and common voices
VOICE_MAP = {
    "en": "en-US",
    "en-in": "en-IN",  # Indian English
    "hi": "hi",  # Hindi
    "bn": "bn",  # Bengali
    "ta": "ta",  # Tamil
    "te": "te",  # Telugu
    "mr": "mr",  # Marathi
    "gu": "gu",  # Gujarati
    "kn": "kn",  # Kannada
    "ml": "ml",  # Malayalam
    "pa": "pa",  # Punjabi
}

# List of available voices for frontend dropdown
VOICES = list(VOICE_MAP.keys())


def split_into_sentences(text: str) -> List[str]:
    """Split text into sentences for gTTS processing."""
    import re
    # Split on sentence-ending punctuation followed by space or end
    sentence_endings = re.compile(r'(?<=[.!?])\s+')
    sentences = sentence_endings.split(text)
    # Filter out empty strings
    return [s.strip() for s in sentences if s.strip()]


def tts(
    text: str,
    voice: str = "en",
    filename: str = "output.mp3",
    play_sound: bool = False,
) -> None:
    """
    Convert text to speech using Google Text-to-Speech (gTTS).

    Args:
        text: The text to convert to speech
        voice: Voice/language code (en, en-in, hi, etc.)
        filename: Output audio file path
        play_sound: Whether to play sound after generation (not implemented for gTTS)
    """
    # Validate voice
    if voice not in VOICE_MAP:
        log(f"[-] Voice '{voice}' not available. Available voices: {', '.join(VOICES)}", "error")
        return

    if not text:
        log("[-] Please specify a text", "error")
        return

    lang_code = VOICE_MAP[voice]

    try:
        # gTTS has a ~500 char limit per request, so split long text
        # into sentences and concatenate the resulting audio files
        if len(text) <= 500:
            tts = gTTS(text=text, lang=lang_code, slow=False)
            tts.save(filename)
        else:
            # Split into sentences and process each
            sentences = split_into_sentences(text)
            
            # Use a temporary file list to store individual MP3 files
            temp_files = []
            
            for i, sentence in enumerate(sentences):
                if not sentence.strip():
                    continue
                    
                # If a single sentence is still too long, chunk it further
                if len(sentence) > 500:
                    # Split by words to respect word boundaries
                    words = sentence.split()
                    chunks = []
                    current_chunk = ""
                    for word in words:
                        if len(current_chunk) + len(word) + 1 <= 500:
                            current_chunk += (" " if current_chunk else "") + word
                        else:
                            if current_chunk:
                                chunks.append(current_chunk)
                            current_chunk = word
                    if current_chunk:
                        chunks.append(current_chunk)
                    
                    for chunk in chunks:
                        with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as tmp:
                            tmp_path = tmp.name
                        tts = gTTS(text=chunk, lang=lang_code, slow=False)
                        tts.save(tmp_path)
                        temp_files.append(tmp_path)
                else:
                    with tempfile.NamedTemporaryFile(suffix='.mp3', delete=False) as tmp:
                        tmp_path = tmp.name
                    tts = gTTS(text=sentence, lang=lang_code, slow=False)
                    tts.save(tmp_path)
                    temp_files.append(tmp_path)

            # Concatenate all MP3 files using moviepy
            try:
                from moviepy import AudioFileClip, concatenate_audioclips
                
                clips = [AudioFileClip(tf) for tf in temp_files]
                final_clip = concatenate_audioclips(clips)
                final_clip.write_audiofile(filename, fps=44100)
                
                # Close clips to free resources
                for clip in clips:
                    clip.close()
                final_clip.close()
            except ImportError:
                # Fallback: if moviepy not available, just use the last temp file
                if temp_files:
                    import shutil
                    shutil.copy(temp_files[-1], filename)
                    log("[!] Warning: moviepy not available, using last segment only", "warning")
            finally:
                # Clean up temp files
                for tf in temp_files:
                    try:
                        os.unlink(tf)
                    except OSError:
                        pass

        log(f"[+] Audio file saved successfully as '{filename}'", "success")
        
        if play_sound:
            try:
                from playsound import playsound
                playsound(filename)
            except ImportError:
                log("[!] playsound not available for audio playback", "warning")

    except Exception as e:
        log(f"[-] An error occurred during TTS: {e}", "error")