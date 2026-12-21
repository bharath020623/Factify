import requests
import re
import time
import html as html_module

from duckduckgo_search import DDGS
from urllib.parse import urlparse


def generate_search_query(claim_text):
    """Create a concise fact-checking search query from the claim text.

    Takes the first 80 characters and strips common filler words.
    """
    query = claim_text[:80]
    filler_words = [
        "I think", "i think",
        "probably", "Probably",
        "approximately", "Approximately",
        "I believe", "i believe",
        "maybe", "Maybe",
        "perhaps", "Perhaps",
        "it seems", "It seems",
        "in my opinion", "In my opinion",
    ]
    for filler in filler_words:
        query = query.replace(filler, "")
    query = re.sub(r'\s+', ' ', query).strip()
    return query


def search_duckduckgo(query, max_results=3):
    """Search DuckDuckGo for the query and return a list of result dicts.

    Each dict has: title, url, domain, snippet.
    Returns an empty list on failure.
    """
    try:
        raw_results = DDGS().text(query, max_results=max_results)
        results = []
        for item in raw_results:
            href = item.get('href', '')
            results.append({
                'title': item.get('title', ''),
                'url': href,
                'domain': urlparse(href).netloc,
                'snippet': item.get('body', ''),
            })
        time.sleep(1)
        return results
    except Exception:
        return []


def search_wikipedia(query, max_results=2):
    """Search Wikipedia for the query and return a list of result dicts.

    Each dict has: title, url, domain, snippet.
    Returns an empty list on failure.
    """
    try:
        params = {
            'action': 'query',
            'list': 'search',
            'srsearch': query,
            'srlimit': max_results,
            'format': 'json',
        }
        response = requests.get(
            'https://en.wikipedia.org/w/api.php',
            params=params,
            headers={'User-Agent': 'TruthLens/1.0 (College Fact Verification Mini Project)'},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()

        search_results = data.get('query', {}).get('search', [])
        results = []
        for entry in search_results:
            title = entry.get('title', '')
            raw_snippet = entry.get('snippet', '')
            clean_snippet = re.sub(r'<[^>]+>', '', raw_snippet)
            clean_snippet = html_module.unescape(clean_snippet)
            url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
            results.append({
                'title': title,
                'url': url,
                'domain': 'en.wikipedia.org',
                'snippet': clean_snippet,
            })
        return results
    except Exception:
        return []


def retrieve_evidence(claim_text):
    """Retrieve evidence for a claim from DuckDuckGo and Wikipedia.

    Tries DuckDuckGo first, supplements with Wikipedia if fewer than 2 results.
    Deduplicates by URL and returns up to 3 results.
    Never fabricates URLs.
    """
    query = generate_search_query(claim_text)

    results = search_duckduckgo(query, max_results=3)

    if len(results) < 2:
        wiki_results = search_wikipedia(query, max_results=2)
        results.extend(wiki_results)

    seen_urls = set()
    deduplicated = []
    for result in results:
        url = result.get('url', '')
        if url and url not in seen_urls:
            seen_urls.add(url)
            deduplicated.append(result)

    return deduplicated[:3]
