"""
Instagram upload is not supported.

The Instagram Graph API requires a verified Meta Business account and
a publicly accessible video URL — it cannot upload from a local file
and is not freely available for personal use.

This stub exists so the rest of the codebase can import upload_reel without errors.
"""

from logstream import log


def upload_reel(video_path: str, title: str, description: str, hashtags: list) -> dict:
    log(
        "[-] Instagram upload is not supported. "
        "Meta Business API requires a paid business account.",
        "warning",
    )
    return {"status": "error", "message": "Instagram upload not supported."}
