import os
import shutil
import subprocess

from moviepy import (
    AudioFileClip,
    CompositeAudioClip,
    VideoFileClip,
    afx,
    concatenate_audioclips,
)
from uuid import uuid4

from gpt import generate_metadata, generate_script, generate_story_script, get_search_terms
from logstream import log
from search import search_for_stock_videos
from google_tts import tts
from utils import (
    BASE_DIR,
    PROJECT_ROOT,
    SONGS_DIR,
    SUBTITLES_DIR,
    TEMP_DIR,
    OUTPUT_DIR,
    choose_random_song,
    ensure_output_dir,
)
from video import combine_videos, generate_subtitles, generate_video, save_video
from youtube import upload_video
from instagram import upload_reel


class PipelineCancelled(Exception):
    pass


def run_generation_pipeline(
    data: dict,
    is_cancelled,
    on_log,
    amount_of_stock_videos: int = 5,
) -> str:
    def emit(message: str, level: str = "info") -> None:
        log(message, level)
        if on_log:
            on_log(message, level)

    def guard_cancelled() -> None:
        if is_cancelled and is_cancelled():
            raise PipelineCancelled("Video generation was cancelled.")

    ensure_output_dir()

    paragraph_number = int(data.get("paragraphNumber", 1))
    ai_model = data.get("aiModel")
    n_threads = data.get("threads")
    subtitles_position = data.get("subtitlesPosition", "center,center")
    text_color = data.get("color", "#FFFF00")
    use_music = data.get("useMusic", False)
    automate_youtube_upload = data.get("automateYoutubeUpload", False)
    automate_instagram_upload = data.get("automateInstagramUpload", False)
    video_type = data.get("videoType", "shorts")  # "shorts" or "story"

    emit("[Video to be generated]", "info")
    emit("   Subject: " + data["videoSubject"], "info")
    emit("   AI Model: " + str(ai_model), "info")
    emit("   Video Type: " + video_type, "info")
    emit("   Custom Prompt: " + str(data.get("customPrompt", "")), "info")

    guard_cancelled()

    voice = data.get("voice", "en") or "en"
    voice_prefix = voice[:2]

    # Generate script based on video type
    if video_type == "story":
        emit("[+] Generating story script...", "info")
        script = generate_story_script(
            data["videoSubject"],
            paragraph_number,
            ai_model,
            voice,
            data.get("customPrompt", ""),
        )
    else:
        emit("[+] Generating shorts script...", "info")
        script = generate_script(
            data["videoSubject"],
            paragraph_number,
            ai_model,
            voice,
            data.get("customPrompt", ""),
        )

    if not script:
        raise RuntimeError("Could not generate a script. Try a different model or prompt.")

    search_terms = get_search_terms(
        data["videoSubject"], amount_of_stock_videos, script, ai_model
    )

    video_urls = []
    for search_term in search_terms:
        guard_cancelled()
        found_urls = search_for_stock_videos(
            search_term, os.getenv("PEXELS_API_KEY"), 15, 10
        )
        for url in found_urls:
            if url not in video_urls:
                video_urls.append(url)
                break

    if not video_urls:
        raise RuntimeError("No videos found to download.")

    video_paths = []
    emit(f"[+] Downloading {len(video_urls)} videos...", "info")

    for video_url in video_urls:
        guard_cancelled()
        try:
            saved_video_path = save_video(video_url)
            video_paths.append(saved_video_path)
        except Exception:
            emit(f"[-] Could not download video: {video_url}", "error")

    emit("[+] Videos downloaded!", "success")
    emit("[+] Script generated!", "success")

    guard_cancelled()

    sentences = [s.strip() for s in script.split(". ") if s.strip()]
    paths = []

    for sentence in sentences:
        guard_cancelled()
        current_tts_path = str(TEMP_DIR / f"{uuid4()}.mp3")
        tts(sentence, voice, filename=current_tts_path)
        audio_clip = AudioFileClip(current_tts_path)
        paths.append(audio_clip)

    final_audio = concatenate_audioclips(paths)
    tts_path = str(TEMP_DIR / f"{uuid4()}.mp3")
    try:
        final_audio.write_audiofile(tts_path)
    finally:
        final_audio.close()
        for audio_clip in paths:
            audio_clip.close()

    subtitles_path = generate_subtitles(
        audio_path=tts_path,
        sentences=sentences,
        audio_clips=paths,
        voice=voice_prefix,
    )

    temp_audio = AudioFileClip(tts_path)
    try:
        combined_video_path = combine_videos(
            video_paths, temp_audio.duration, 5, n_threads or 2
        )
    finally:
        temp_audio.close()

    try:
        final_video_path = generate_video(
            combined_video_path,
            tts_path,
            subtitles_path,
            n_threads or 2,
            subtitles_position,
            text_color,
        )
    except Exception as err:
        raise RuntimeError(
            f"Could not render final video. Check font/ImageMagick setup. ({err})"
        ) from err

    title, description, keywords = generate_metadata(
        data["videoSubject"], script, ai_model
    )

    emit("[-] Metadata for YouTube upload:", "info")
    emit(f"   Title: {title}", "info")
    emit(f"   Description: {description}", "info")
    emit(f"   Keywords: {', '.join(keywords)}", "info")

    # YouTube upload
    if automate_youtube_upload:
        client_secrets_file = str((BASE_DIR / "client_secret.json").resolve())
        if not os.path.exists(client_secrets_file):
            emit("[-] client_secret.json missing. Skipping YouTube upload.", "warning")
            emit("[-] Download it from Google Cloud Console and place it in Backend/", "error")
        else:
            try:
                video_response = upload_video(
                    video_path=str((TEMP_DIR / final_video_path).resolve()),
                    title=title,
                    description=description,
                    category="28",
                    keywords=",".join(keywords),
                    privacy_status="private",
                )
                emit(f"[+] YouTube upload successful! Video ID: {video_response.get('id')}", "success")
            except Exception as err:
                emit(f"[-] YouTube upload failed: {err}", "error")

    # Instagram upload
    if automate_instagram_upload:
        instagram_result = upload_reel(
            video_path=str((TEMP_DIR / final_video_path).resolve()),
            title=title,
            description=description,
            hashtags=keywords,
        )
        if instagram_result.get("status") == "success":
            emit(f"[+] Instagram upload successful: {instagram_result.get('id')}", "success")
        else:
            emit(f"[-] Instagram upload failed: {instagram_result.get('message')}", "error")

    # Save final video to output folder
    final_output_path = str(OUTPUT_DIR / final_video_path)
    rendered_video_path = str(TEMP_DIR / final_video_path)

    if use_music:
        song_path = choose_random_song()
        if not song_path:
            emit("[-] No songs found in Songs/. Skipping background music.", "warning")
            use_music = False

    if use_music and song_path:
        render_threads = n_threads or (os.cpu_count() or 2)
        mixed_audio_path = str(TEMP_DIR / f"{uuid4()}_mixed_audio.m4a")
        try:
            video_clip = VideoFileClip(rendered_video_path)
            original_duration = video_clip.duration
            original_audio = video_clip.audio
            song_clip = AudioFileClip(song_path).with_fps(44100)
            song_clip = song_clip.with_effects([afx.AudioLoop(duration=original_duration)])
            song_clip = song_clip.with_volume_scaled(0.1).with_fps(44100)
            mixed_audio = CompositeAudioClip([original_audio, song_clip]).with_duration(
                original_duration
            )
            mixed_audio.write_audiofile(mixed_audio_path, fps=44100, codec="aac", bitrate="192k")
            video_clip.close()
            mixed_audio.close()
            song_clip.close()

            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-i", rendered_video_path,
                    "-i", mixed_audio_path,
                    "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
                    final_output_path,
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        except Exception as err:
            emit(f"[!] Music mix failed ({err}), saving without music.", "warning")
            shutil.copy2(rendered_video_path, final_output_path)
        finally:
            if os.path.exists(mixed_audio_path):
                os.remove(mixed_audio_path)
    else:
        emit(f"[+] Saving video to: {final_output_path}", "info")
        try:
            shutil.copy2(rendered_video_path, final_output_path)
        except Exception as err:
            emit(f"[-] Could not copy to output folder: {err}", "warning")
            final_output_path = rendered_video_path

    emit(f"[+] Video generated: {final_video_path}!", "success")

    # Kill any lingering ffmpeg processes (macOS/Linux only)
    if shutil.which("pkill"):
        subprocess.run(["pkill", "-f", "ffmpeg"], check=False, capture_output=True)

    return final_video_path
