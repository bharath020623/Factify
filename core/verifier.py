import os
import json
import re

from google import genai
from google.genai import types
from core.evidence_retriever import retrieve_evidence

DEFAULT_MODEL = "gemini-3.5-flash-lite"


def verify_claim(claim_text, evidence_list, api_key, model_name=DEFAULT_MODEL):
    """Verify a single claim against the provided evidence using Gemini.

    Returns a dict with: verdict, short_explanation, evidence_mapping.
    """
    if not evidence_list:
        return {
            "verdict": "Insufficient Evidence",
            "short_explanation": (
                "No relevant sources were found to verify or refute this claim. "
                "The claim could not be checked against any available evidence."
            ),
            "evidence_mapping": [],
        }

    try:
        client = genai.Client(api_key=api_key)

        evidence_lines = []
        for i, ev in enumerate(evidence_list):
            evidence_lines.append(
                f"[{i}] Title: {ev.get('title', 'N/A')} | "
                f"Domain: {ev.get('domain', 'N/A')} | "
                f"Snippet: {ev.get('snippet', 'N/A')}"
            )
        evidence_block = '\n'.join(evidence_lines)

        prompt = (
            "You are a fact-checking analyst. Evaluate this claim STRICTLY against "
            "the provided evidence. Do not use prior knowledge.\n\n"
            f"Claim: {claim_text}\n\n"
            f"Evidence:\n{evidence_block}\n\n"
            "Return JSON: "
            '{"verdict": "Supported|Contradicted|Mixed Evidence|Insufficient Evidence", '
            '"short_explanation": "2-3 sentences explaining your assessment based on the evidence.", '
            '"evidence_mapping": [{"source_index": 0, '
            '"stance": "Supporting|Contradicting|Neutral", '
            '"relevance_note": "Brief note on how this source relates to the claim"}]}'
        )

        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )

        response_text = response.text or ""

        try:
            result = json.loads(response_text)
        except json.JSONDecodeError:
            json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
            if json_match:
                result = json.loads(json_match.group(0))
            else:
                return {
                    "verdict": "Insufficient Evidence",
                    "short_explanation": "Could not parse the verification response.",
                    "evidence_mapping": [],
                }

        valid_verdicts = [
            "Supported", "Contradicted", "Mixed Evidence", "Insufficient Evidence"
        ]
        if result.get("verdict") not in valid_verdicts:
            result["verdict"] = "Insufficient Evidence"

        if "short_explanation" not in result:
            result["short_explanation"] = "No explanation was provided."
        if "evidence_mapping" not in result or not isinstance(result["evidence_mapping"], list):
            result["evidence_mapping"] = []

        return result

    except Exception as e:
        err_str = str(e)
        if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str or "quota" in err_str.lower():
            note = "Verification skipped due to Gemini API rate limit (429). Please retry shortly."
        else:
            note = "An API error occurred during verification. The claim could not be evaluated."
        return {
            "verdict": "Insufficient Evidence",
            "short_explanation": note,
            "evidence_mapping": [],
        }


def run_full_verification(claims, api_key, model_name=DEFAULT_MODEL, progress_callback=None):
    """Run the full verification pipeline on a list of extracted claims.

    For each claim:
      - Opinions and Hypotheses are labelled directly without evidence search.
      - Factual Claims are searched for evidence and verified with Gemini.

    Returns a list of fully processed claim dicts with:
      claim_text, statement_type, verdict, explanation, confidence_note,
      sources (list), evidence_mapping (list).
    """
    processed_claims = []
    factual_indices = [
        idx for idx, c in enumerate(claims)
        if c.get("statement_type", "Factual Claim") not in ("Opinion", "Hypothesis")
    ]

    # Step A: Retrieve evidence for all factual claims
    evidence_by_idx = {}
    for idx in factual_indices:
        claim_text = claims[idx].get("claim_text", "")
        evidence_by_idx[idx] = retrieve_evidence(claim_text)

    if progress_callback:
        progress_callback("evaluating")

    for idx, claim in enumerate(claims):
        claim_text = claim.get("claim_text", "")
        statement_type = claim.get("statement_type", "Factual Claim")
        explanation = claim.get("explanation", "")

        if statement_type in ("Opinion", "Hypothesis"):
            processed_claims.append({
                "claim_text": claim_text,
                "statement_type": statement_type,
                "verdict": "Opinion / Hypothesis",
                "explanation": explanation or (
                    f"Classified as {statement_type}; subjective or speculative statements skip web fact-checking."
                ),
                "confidence_note": (
                    "This statement is subjective or speculative and "
                    "cannot be verified against factual evidence."
                ),
                "sources": [],
                "evidence_mapping": [],
            })
        else:
            evidence_list = evidence_by_idx.get(idx, [])
            verification_result = verify_claim(
                claim_text, evidence_list, api_key, model_name=model_name
            )

            sources = []
            for ev in evidence_list:
                sources.append({
                    "title": ev.get("title", ""),
                    "url": ev.get("url", ""),
                    "domain": ev.get("domain", ""),
                    "published_date": ev.get("published_date", ""),
                    "snippet": ev.get("snippet", ""),
                })

            processed_claims.append({
                "claim_text": claim_text,
                "statement_type": statement_type,
                "verdict": verification_result.get("verdict", "Insufficient Evidence"),
                "explanation": verification_result.get(
                    "short_explanation",
                    "No explanation available.",
                ),
                "confidence_note": (
                    f"Based on {len(evidence_list)} retrieved source(s) evaluated."
                ),
                "sources": sources,
                "evidence_mapping": verification_result.get("evidence_mapping", []),
            })

    return processed_claims
