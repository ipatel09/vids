"""
Instagram Reels upload module using Instagram Graph API.

This module handles uploading videos as Instagram Reels via the Meta Graph API.
Requires INSTAGRAM_ACCESS_TOKEN and INSTAGRAM_ACCOUNT_ID environment variables.
"""

import os
import time
from pathlib import Path

import requests

from logstream import log

# Graph API configuration
GRAPH_API_VERSION = "v18.0"
GRAPH_API_BASE = f"https://graph.facebook.com/{GRAPH_API_VERSION}"

# Required environment variables
REQUIRED_ENV_VARS = ["INSTAGRAM_ACCESS_TOKEN", "INSTAGRAM_ACCOUNT_ID"]


def _check_env_vars() -> tuple[str, str]:
    """
    Validate that required Instagram environment variables are set.

    Returns:
        tuple[str, str]: The access token and account ID.

    Raises:
        EnvironmentError: If required env vars are missing.
    """
    access_token = os.environ.get("INSTAGRAM_ACCESS_TOKEN")
    account_id = os.environ.get("INSTAGRAM_ACCOUNT_ID")

    if not access_token:
        raise EnvironmentError(
            "INSTAGRAM_ACCESS_TOKEN environment variable is not set. "
            "Please configure your Instagram Graph API access token."
        )

    if not account_id:
        raise EnvironmentError(
            "INSTAGRAM_ACCOUNT_ID environment variable is not set. "
            "Please configure your Instagram Business Account ID."
        )

    return access_token, account_id


def _is_public_url(path: str) -> bool:
    """
    Check if the given path is a public HTTP/HTTPS URL.

    Args:
        path (str): The video path or URL.

    Returns:
        bool: True if it's a public URL, False if it's a local file path.
    """
    return path.startswith("http://") or path.startswith("https://")


def _get_video_url(video_path: str) -> str:
    """
    Resolve the video path to a URL for the Graph API.

    Instagram Graph API requires a publicly accessible video URL.
    This function validates that the input is a public URL.

    Args:
        video_path (str): Local file path or public URL to the video.

    Returns:
        str: The public URL to access the video.

    Raises:
        ValueError: If the video path is not a public URL.
    """
    if _is_public_url(video_path):
        return video_path

    # For local files, we would need to serve them publicly
    # Options include: ngrok, localtunnel, or a self-hosted file server
    raise ValueError(
        f"Instagram Graph API requires a publicly accessible video URL. "
        f"The provided path '{video_path}' appears to be a local file. "
        f"Please either:\n"
        f"  1. Use a public URL (e.g., https://your-server.com/video.mp4)\n"
        f"  2. Use ngrok to expose your local server: ngrok http 8080\n"
        f"  3. Host the video file on a public server first"
    )


def _create_media_container(
    account_id: str, access_token: str, video_url: str, caption: str
) -> str:
    """
    Create a media container for the reel upload.

    Args:
        account_id (str): The Instagram Business Account ID.
        access_token (str): The Graph API access token.
        video_url (str): Public URL of the video.
        caption (str): The caption/description for the reel.

    Returns:
        str: The container ID for the created media.

    Raises:
        requests.RequestException: If the API call fails.
    """
    url = f"{GRAPH_API_BASE}/{account_id}/media"
    params = {
        "media_type": "REELS",
        "video_url": video_url,
        "caption": caption,
        "access_token": access_token,
    }

    log(f" => Creating Instagram media container...", "info")
    response = requests.post(url, params=params, timeout=60)
    response.raise_for_status()

    data = response.json()
    if "id" not in data:
        error_msg = data.get("error", {}).get("message", "Unknown error")
        raise requests.HTTPError(f"Failed to create media container: {error_msg}")

    container_id = data["id"]
    log(f" => Media container created: {container_id}", "info")
    return container_id


def _poll_container_status(container_id: str, access_token: str, max_attempts: int = 60) -> bool:
    """
    Poll the container status until the video is processed.

    Args:
        container_id (str): The media container ID.
        access_token (str): The Graph API access token.
        max_attempts (int): Maximum polling attempts (default 60).

    Returns:
        bool: True if status is FINISHED, False otherwise.

    Raises:
        requests.RequestException: If polling fails.
        TimeoutError: If max attempts reached without FINISHED status.
    """
    url = f"{GRAPH_API_BASE}/{container_id}"
    params = {"fields": "status_code", "access_token": access_token}

    for attempt in range(max_attempts):
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()

        data = response.json()
        status_code = data.get("status_code", "")

        log(f" => Container status: {status_code} (attempt {attempt + 1}/{max_attempts})", "info")

        if status_code == "FINISHED":
            return True

        if status_code in ("ERROR", "FAILED"):
            error_msg = data.get("status_info", {}).get("error_message", status_code)
            raise RuntimeError(f"Container processing failed: {error_msg}")

        # Wait before next poll (2 seconds)
        time.sleep(2)

    raise TimeoutError(
        f"Timeout waiting for container {container_id} to finish processing "
        f"after {max_attempts} attempts"
    )


def _publish_media(account_id: str, access_token: str, creation_id: str) -> str:
    """
    Publish the media container as a Reel.

    Args:
        account_id (str): The Instagram Business Account ID.
        access_token (str): The Graph API access token.
        creation_id (str): The media container creation ID.

    Returns:
        str: The Instagram Media ID of the published reel.

    Raises:
        requests.RequestException: If the API call fails.
    """
    url = f"{GRAPH_API_BASE}/{account_id}/media_publish"
    params = {
        "creation_id": creation_id,
        "access_token": access_token,
    }

    log(f" => Publishing media...", "info")
    response = requests.post(url, params=params, timeout=30)
    response.raise_for_status()

    data = response.json()
    if "id" not in data:
        error_msg = data.get("error", {}).get("message", "Unknown error")
        raise requests.HTTPError(f"Failed to publish media: {error_msg}")

    media_id = data["id"]
    log(f" => Reel published successfully: {media_id}", "success")
    return media_id


def upload_reel(video_path: str, title: str, description: str, hashtags: list) -> dict:
    """
    Upload a video as an Instagram Reel.

    This function uploads a video to Instagram using the Graph API.
    The video must be accessible via a public URL.

    Args:
        video_path (str): Path or public URL to the video file.
        title (str): Title of the reel (used in logs).
        description (str): Description/caption for the reel.
        hashtags (list): List of hashtag strings to append to description.

    Returns:
        dict: Response with status and details.
            On success: {"status": "success", "id": "<media_id>"}
            On error: {"status": "error", "message": "<error_description>"}
    """
    try:
        # Validate environment
        access_token, account_id = _check_env_vars()

        # Build caption with hashtags
        hashtag_text = " ".join(f"#{tag}" if not tag.startswith("#") else tag for tag in hashtags)
        full_caption = f"{description}\n\n{hashtag_text}" if hashtag_text else description

        log(f"[Instagram] Starting upload: {title}", "info")

        # Get public video URL
        try:
            video_url = _get_video_url(video_path)
        except ValueError as e:
            log(f"[-] {str(e)}", "error")
            return {"status": "error", "message": str(e)}

        # Create media container
        container_id = _create_media_container(account_id, access_token, video_url, full_caption)

        # Poll for processing completion
        log(f" => Waiting for video processing...", "info")
        _poll_container_status(container_id, access_token)

        # Publish the reel
        media_id = _publish_media(account_id, access_token, container_id)

        return {
            "status": "success",
            "id": media_id,
            "url": f"https://www.instagram.com/reel/{media_id}/",
        }

    except requests.RequestException as e:
        error_msg = f"Instagram API error: {str(e)}"
        log(f"[-] {error_msg}", "error")
        return {"status": "error", "message": error_msg}

    except TimeoutError as e:
        error_msg = f"Instagram upload timeout: {str(e)}"
        log(f"[-] {error_msg}", "error")
        return {"status": "error", "message": error_msg}

    except RuntimeError as e:
        error_msg = f"Instagram processing error: {str(e)}"
        log(f"[-] {error_msg}", "error")
        return {"status": "error", "message": error_msg}

    except EnvironmentError as e:
        error_msg = f"Instagram configuration error: {str(e)}"
        log(f"[-] {error_msg}", "error")
        return {"status": "error", "message": error_msg}

    except Exception as e:
        error_msg = f"Unexpected error during Instagram upload: {str(e)}"
        log(f"[-] {error_msg}", "error")
        return {"status": "error", "message": error_msg}