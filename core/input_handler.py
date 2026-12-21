import re

from youtube_transcript_api import YouTubeTranscriptApi


def extract_youtube_id(url):
    """Extract video ID from various YouTube URL formats."""
    patterns = [
        r'(?:https?://)?(?:www\.)?youtube\.com/watch\?.*v=([a-zA-Z0-9_-]{11})',
        r'(?:https?://)?youtu\.be/([a-zA-Z0-9_-]{11})',
        r'(?:https?://)?(?:www\.)?youtube\.com/embed/([a-zA-Z0-9_-]{11})',
        r'(?:https?://)?(?:www\.)?youtube\.com/shorts/([a-zA-Z0-9_-]{11})',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    return None


def get_youtube_transcript(video_id):
    """Fetch transcript for a YouTube video by its ID.

    Supports both youtube-transcript-api >= 1.0 (instance.fetch) and < 1.0
    (get_transcript). Tries English first, then falls back to any available
    language. Returns the full transcript as a single joined string.
    """
    try:
        if hasattr(YouTubeTranscriptApi, "get_transcript"):
            try:
                transcript_entries = YouTubeTranscriptApi.get_transcript(
                    video_id, languages=['en']
                )
            except Exception:
                transcript_entries = YouTubeTranscriptApi.get_transcript(video_id)
        else:
            api = YouTubeTranscriptApi()
            try:
                transcript_entries = api.fetch(video_id, languages=['en'])
            except Exception:
                transcript_entries = api.fetch(video_id)

        parts = []
        for entry in transcript_entries:
            if isinstance(entry, dict):
                parts.append(entry.get('text', ''))
            else:
                parts.append(getattr(entry, 'text', ''))
        full_text = ' '.join(p for p in parts if p).strip()
        if not full_text:
            raise ValueError("Transcript was empty.")
        return full_text
    except Exception as e:
        raise ValueError(
            f"Could not retrieve transcript for video '{video_id}'. "
            f"Captions may be disabled or unavailable. Details: {e}"
        )


def process_uploaded_file(uploaded_file):
    """Read a Streamlit UploadedFile and return its contents as a UTF-8 string."""
    raw_bytes = uploaded_file.read()
    text = raw_bytes.decode('utf-8')
    return text
