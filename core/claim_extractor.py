import os
import json
import re

import nltk

try:
    nltk.data.find('tokenizers/punkt_tab')
except LookupError:
    try:
        nltk.download('punkt_tab', quiet=True)
    except Exception:
        pass

from nltk.tokenize import sent_tokenize
from google import genai
from google.genai import types

DEFAULT_MODEL = "gemini-3.5-flash-lite"


def preprocess_text(text):
    """Clean whitespace, limit to 3000 chars, and sentence-tokenize."""
    text = re.sub(r'\s+', ' ', text).strip()
    text = text[:3000]
    try:
        sentences = sent_tokenize(text)
    except LookupError:
        sentences = re.split(r'(?<=[.!?])\s+', text)
    cleaned_text = ' '.join(s for s in sentences if s)
    return cleaned_text


def extract_claims(text, api_key, model_name=DEFAULT_MODEL):
    """Extract up to 6 classified claims from the given text using Gemini.

    Each claim is returned as a dict with keys:
      - claim_text: the atomic statement
      - statement_type: 'Factual Claim', 'Opinion', or 'Hypothesis'
      - explanation: brief reason for the classification

    Raises RuntimeError with a user-friendly message on API/rate-limit errors.
    """
    if not api_key or not api_key.strip():
        raise RuntimeError("Missing GEMINI_API_KEY. Please configure it in your .env file.")

    try:
        processed_text = preprocess_text(text)
        if not processed_text:
            return []

        client = genai.Client(api_key=api_key)

        prompt = (
            "You are an expert fact-checking analyst. "
            "Extract up to 6 distinct, atomic statements from the following text. "
            "Classify each as 'Factual Claim' (verifiable against evidence), "
            "'Opinion' (subjective judgment), or 'Hypothesis' (speculative/forward-looking). "
            "Return valid JSON: "
            '{"claims": [{"claim_text": "...", "statement_type": "Factual Claim|Opinion|Hypothesis", '
            '"explanation": "Brief reason for this classification"}]}\n\n'
            f"Text:\n{processed_text}"
        )

        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )

        response_text = response.text or ""

        try:
            parsed = json.loads(response_text)
        except json.JSONDecodeError:
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group(0))
            else:
                return []

        raw_claims = parsed.get("claims", [])
        allowed_types = {"Factual Claim", "Opinion", "Hypothesis"}
        normalized = []
        for item in raw_claims[:6]:
            if not isinstance(item, dict):
                continue
            claim_text = str(item.get("claim_text", "")).strip()
            if not claim_text:
                continue
            stype = item.get("statement_type", "Factual Claim")
            if stype not in allowed_types:
                stype = "Factual Claim"
            explanation = str(item.get("explanation", "")).strip()
            if not explanation and stype in ("Opinion", "Hypothesis"):
                explanation = (
                    f"Classified as {stype} because it expresses a subjective or speculative "
                    "viewpoint rather than an empirically verifiable assertion."
                )
            normalized.append({
                "claim_text": claim_text,
                "statement_type": stype,
                "explanation": explanation,
            })
        return normalized

    except Exception as e:
        err_str = str(e)
        if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "quota" in err_str.lower():
            raise RuntimeError(
                "Gemini API rate limit reached (429). Please wait a moment and try again."
            ) from e
        if "API_KEY_INVALID" in err_str or "401" in err_str or "403" in err_str:
            raise RuntimeError(
                "Invalid or unauthorized GEMINI_API_KEY. Please check your .env configuration."
            ) from e
        raise RuntimeError(f"Claim extraction failed: {err_str}") from e
