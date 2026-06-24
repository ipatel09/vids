"""
YouTube upload using google-auth-oauthlib (free, no paid API required).
Requires: Backend/client_secret.json (downloaded from Google Cloud Console).

First run: opens browser for OAuth consent. Token saved to Backend/youtube_token.json.
Subsequent runs: uses saved token automatically.
"""

import os
import time
import random
from pathlib import Path

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials

from logstream import log

BASE_DIR = Path(__file__).resolve().parent
CLIENT_SECRETS_FILE = BASE_DIR / "client_secret.json"
TOKEN_FILE = BASE_DIR / "youtube_token.json"

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
MAX_RETRIES = 10
RETRIABLE_STATUS_CODES = [500, 502, 503, 504]


def _get_authenticated_service():
    creds = None

    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not CLIENT_SECRETS_FILE.exists():
                raise FileNotFoundError(
                    f"client_secret.json not found at {CLIENT_SECRETS_FILE}. "
                    "Download it from Google Cloud Console > APIs & Services > Credentials."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                str(CLIENT_SECRETS_FILE), SCOPES
            )
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return build("youtube", "v3", credentials=creds)


def _resumable_upload(insert_request) -> dict:
    response = None
    retry = 0
    while response is None:
        try:
            log(" => Uploading to YouTube...", "info")
            status, response = insert_request.next_chunk()
            if response and "id" in response:
                log(f"[+] YouTube upload successful! Video ID: {response['id']}", "success")
                return response
        except HttpError as e:
            if e.resp.status in RETRIABLE_STATUS_CODES:
                log(f"[-] Retriable HTTP error {e.resp.status}, retrying...", "warning")
            else:
                raise
        except (IOError, Exception) as e:
            log(f"[-] Retriable error: {e}", "warning")

        retry += 1
        if retry > MAX_RETRIES:
            raise RuntimeError("YouTube upload failed after max retries.")

        sleep_time = random.random() * (2 ** retry)
        log(f" => Retrying in {sleep_time:.1f}s...", "info")
        time.sleep(sleep_time)


def upload_video(
    video_path: str,
    title: str,
    description: str,
    category: str = "28",
    keywords: str = "",
    privacy_status: str = "private",
) -> dict:
    youtube = _get_authenticated_service()

    tags = [k.strip() for k in keywords.split(",") if k.strip()] if keywords else []

    body = {
        "snippet": {
            "title": title,
            "description": description,
            "tags": tags,
            "categoryId": category,
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    insert_request = youtube.videos().insert(
        part=",".join(body.keys()),
        body=body,
        media_body=MediaFileUpload(video_path, chunksize=-1, resumable=True),
    )

    return _resumable_upload(insert_request)
