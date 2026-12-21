import sqlite3
import os
import pandas as pd
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "truthlens.db")


def get_connection():
    """Return a sqlite3 connection with foreign keys enabled and Row factory."""
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create all 6 tables if they do not already exist."""
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT,
            password_hash TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Media (
            media_id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            title TEXT NOT NULL,
            source_type TEXT NOT NULL CHECK (source_type IN ('text', 'transcript', 'youtube')),
            source_url TEXT,
            raw_content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES Users (user_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Claims (
            claim_id INTEGER PRIMARY KEY AUTOINCREMENT,
            media_id INTEGER NOT NULL,
            claim_text TEXT NOT NULL,
            statement_type TEXT NOT NULL CHECK (statement_type IN ('Factual Claim', 'Opinion', 'Hypothesis')),
            verdict TEXT CHECK (verdict IN ('Supported', 'Contradicted', 'Mixed Evidence', 'Insufficient Evidence', 'Opinion / Hypothesis')),
            explanation TEXT,
            confidence_note TEXT,
            FOREIGN KEY (media_id) REFERENCES Media (media_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Sources (
            source_id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            url TEXT,
            domain TEXT,
            published_date TEXT,
            snippet TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Claim_Evidence (
            evidence_id INTEGER PRIMARY KEY AUTOINCREMENT,
            claim_id INTEGER NOT NULL,
            source_id INTEGER NOT NULL,
            stance TEXT CHECK (stance IN ('Supporting', 'Contradicting', 'Neutral')),
            relevance_note TEXT,
            FOREIGN KEY (claim_id) REFERENCES Claims (claim_id),
            FOREIGN KEY (source_id) REFERENCES Sources (source_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Analysis_Results (
            result_id INTEGER PRIMARY KEY AUTOINCREMENT,
            media_id INTEGER NOT NULL,
            total_claims INTEGER DEFAULT 0,
            supported_count INTEGER DEFAULT 0,
            contradicted_count INTEGER DEFAULT 0,
            mixed_count INTEGER DEFAULT 0,
            insufficient_count INTEGER DEFAULT 0,
            opinion_count INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (media_id) REFERENCES Media (media_id)
        )
    """)

    conn.commit()
    conn.close()


def create_user(username, email, password_hash):
    """Insert a new user and return the user_id."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO Users (username, email, password_hash) VALUES (?, ?, ?)",
        (username, email, password_hash),
    )
    user_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return user_id


def get_user_by_username(username):
    """Return a user dict by username, or None if not found."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM Users WHERE username = ?", (username,))
    row = cursor.fetchone()
    conn.close()
    if row is None:
        return None
    return dict(row)


def insert_media(user_id, title, source_type, source_url, raw_content):
    """Insert a media record and return the media_id."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO Media (user_id, title, source_type, source_url, raw_content) VALUES (?, ?, ?, ?, ?)",
        (user_id, title, source_type, source_url, raw_content),
    )
    media_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return media_id


def insert_claim(media_id, claim_text, statement_type, verdict, explanation, confidence_note):
    """Insert a claim record and return the claim_id."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO Claims (media_id, claim_text, statement_type, verdict, explanation, confidence_note) VALUES (?, ?, ?, ?, ?, ?)",
        (media_id, claim_text, statement_type, verdict, explanation, confidence_note),
    )
    claim_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return claim_id


def insert_source(title, url, domain, published_date, snippet):
    """Insert a source record and return the source_id."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO Sources (title, url, domain, published_date, snippet) VALUES (?, ?, ?, ?, ?)",
        (title, url, domain, published_date, snippet),
    )
    source_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return source_id


def insert_evidence(claim_id, source_id, stance, relevance_note):
    """Insert a claim-evidence link and return the evidence_id."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO Claim_Evidence (claim_id, source_id, stance, relevance_note) VALUES (?, ?, ?, ?)",
        (claim_id, source_id, stance, relevance_note),
    )
    evidence_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return evidence_id


def insert_analysis_result(media_id, total_claims, supported_count, contradicted_count, mixed_count, insufficient_count, opinion_count):
    """Insert an analysis result and return the result_id."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO Analysis_Results (media_id, total_claims, supported_count, contradicted_count, mixed_count, insufficient_count, opinion_count) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (media_id, total_claims, supported_count, contradicted_count, mixed_count, insufficient_count, opinion_count),
    )
    result_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return result_id


def get_all_analyses():
    """Return a list of dicts joining Media and Analysis_Results."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            m.media_id,
            m.title,
            m.source_type,
            m.source_url,
            m.created_at,
            a.total_claims,
            a.supported_count,
            a.contradicted_count,
            a.mixed_count,
            a.insufficient_count,
            a.opinion_count
        FROM Media m
        JOIN Analysis_Results a ON m.media_id = a.media_id
        ORDER BY m.created_at DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_analysis_detail(media_id):
    """Return a dict with 'media' info and 'claims' list (each claim includes its 'evidence' list)."""
    conn = get_connection()
    cursor = conn.cursor()

    # Fetch media info
    cursor.execute("SELECT * FROM Media WHERE media_id = ?", (media_id,))
    media_row = cursor.fetchone()
    if media_row is None:
        conn.close()
        return None
    media = dict(media_row)

    # Fetch claims for this media
    cursor.execute("SELECT * FROM Claims WHERE media_id = ?", (media_id,))
    claim_rows = cursor.fetchall()
    claims = []
    for claim_row in claim_rows:
        claim = dict(claim_row)

        # Fetch evidence for this claim, joined with Sources
        cursor.execute("""
            SELECT
                ce.evidence_id,
                ce.claim_id,
                ce.source_id,
                ce.stance,
                ce.relevance_note,
                s.title,
                s.url,
                s.domain,
                s.published_date,
                s.snippet
            FROM Claim_Evidence ce
            JOIN Sources s ON ce.source_id = s.source_id
            WHERE ce.claim_id = ?
        """, (claim["claim_id"],))
        evidence_rows = cursor.fetchall()
        claim["evidence"] = [dict(e) for e in evidence_rows]
        claims.append(claim)

    conn.close()
    return {"media": media, "claims": claims}


def get_table_data(table_name):
    """Return a pandas DataFrame for the given table. Validates table name to prevent SQL injection."""
    allowed_tables = ["Users", "Media", "Claims", "Sources", "Claim_Evidence", "Analysis_Results"]
    if table_name not in allowed_tables:
        raise ValueError(f"Invalid table name: {table_name}. Allowed tables: {allowed_tables}")
    conn = get_connection()
    df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
    conn.close()
    return df


def seed_sample_data():
    """Seed the database with one complete realistic sample analysis if Media table is empty."""
    conn = get_connection()
    cursor = conn.cursor()

    # Check if Media table already has data
    cursor.execute("SELECT COUNT(*) FROM Media")
    count = cursor.fetchone()[0]
    if count > 0:
        conn.close()
        return

    # --- Guest User ---
    cursor.execute(
        "INSERT OR IGNORE INTO Users (username, email, password_hash) VALUES (?, ?, ?)",
        ("guest", "guest@truthlens.local", ""),
    )
    cursor.execute("SELECT user_id FROM Users WHERE username = 'guest'")
    user_id = cursor.fetchone()[0]

    # --- Media ---
    raw_content = (
        "Vitamin C, also known as ascorbic acid, has long been associated with immune health and cold prevention. "
        "First isolated in 1928 by the Nobel Prize-winning scientist Albert Szent-Györgyi, vitamin C quickly became "
        "one of the most studied nutrients in modern medicine. Research suggests that regular supplementation can "
        "reduce the duration of colds by approximately 8% in adults, though megadose claims remain controversial. "
        "The recommended daily allowance for most adults falls between 65 and 90 milligrams per day, according to "
        "major health organizations. In my view, vitamin C is probably the single most important nutrient for "
        "maintaining immune health, surpassing even zinc and vitamin D in overall significance. Looking ahead, "
        "future research may uncover additional mechanisms by which vitamin C modulates immune response pathways, "
        "potentially leading to new therapeutic applications for autoimmune and inflammatory conditions."
    )
    cursor.execute(
        "INSERT INTO Media (user_id, title, source_type, source_url, raw_content) VALUES (?, ?, ?, ?, ?)",
        (user_id, "The Science of Vitamin C and Common Cold Prevention", "text", None, raw_content),
    )
    media_id = cursor.lastrowid

    # --- Claims ---
    claims_data = [
        (
            "Vitamin C was first isolated in 1928 by Albert Szent-Györgyi.",
            "Factual Claim",
            "Supported",
            "Historical records confirm that Albert Szent-Györgyi first isolated vitamin C (ascorbic acid) in 1928. He was later awarded the Nobel Prize in Physiology or Medicine in 1937 for this discovery.",
            "High confidence — well-documented historical fact.",
        ),
        (
            "Regular vitamin C supplementation reduces the duration of colds by approximately 8% in adults.",
            "Factual Claim",
            "Supported",
            "A major Cochrane review of 29 trials involving over 11,000 participants found that regular vitamin C supplementation reduced cold duration by about 8% in adults. The effect is modest but statistically significant.",
            "High confidence — supported by systematic review evidence.",
        ),
        (
            "Taking megadoses of vitamin C can completely prevent the common cold.",
            "Factual Claim",
            "Contradicted",
            "Multiple systematic reviews and randomized controlled trials have shown that high-dose vitamin C supplementation does not prevent the onset of colds in the general population. While some reduction in duration has been observed, complete prevention is not supported by the evidence.",
            "High confidence — contradicted by multiple high-quality studies.",
        ),
        (
            "The recommended daily allowance of vitamin C for most adults is 65 to 90 milligrams per day.",
            "Factual Claim",
            "Supported",
            "Major health organizations including the National Institutes of Health recommend 65 to 90 milligrams of vitamin C per day for most adults, with an upper limit of 2,000 milligrams per day.",
            "High confidence — aligns with official dietary guidelines.",
        ),
        (
            "Vitamin C is probably the single most important nutrient for maintaining immune health.",
            "Opinion",
            "Opinion / Hypothesis",
            "This is a subjective value judgment that ranks vitamin C above all other nutrients for immune health. While vitamin C does play a role in immune function, the claim that it is the 'single most important' nutrient is a matter of personal opinion, not an empirically testable fact.",
            "Not applicable — opinion statement.",
        ),
        (
            "Future research may uncover additional mechanisms by which vitamin C modulates immune response pathways.",
            "Hypothesis",
            "Opinion / Hypothesis",
            "This is a forward-looking hypothesis about future scientific discoveries. It is speculative in nature and cannot be verified or falsified with current evidence. It represents a reasonable scientific prediction but remains unproven.",
            "Not applicable — speculative hypothesis.",
        ),
    ]

    claim_ids = []
    for claim_text, statement_type, verdict, explanation, confidence_note in claims_data:
        cursor.execute(
            "INSERT INTO Claims (media_id, claim_text, statement_type, verdict, explanation, confidence_note) VALUES (?, ?, ?, ?, ?, ?)",
            (media_id, claim_text, statement_type, verdict, explanation, confidence_note),
        )
        claim_ids.append(cursor.lastrowid)

    # --- Sources ---
    sources_data = [
        (
            "Vitamin C",
            "https://en.wikipedia.org/wiki/Vitamin_C",
            "en.wikipedia.org",
            "2026-10-01",
            "Vitamin C (also known as ascorbic acid) is a water-soluble vitamin found in citrus and other fruits and vegetables. It was first isolated in 1928 by Albert Szent-Györgyi.",
        ),
        (
            "Common cold",
            "https://en.wikipedia.org/wiki/Common_cold",
            "en.wikipedia.org",
            "2026-10-01",
            "A 2013 Cochrane review found that regular supplementation with vitamin C reduced the average duration of colds by 8% in adults and 14% in children, though it did not prevent the onset of colds in the general population.",
        ),
        (
            "Albert Szent-Györgyi",
            "https://en.wikipedia.org/wiki/Albert_Szent-Gy%C3%B6rgyi",
            "en.wikipedia.org",
            "2026-10-01",
            "Albert Szent-Györgyi de Nagyrápolt was a Hungarian biochemist who won the Nobel Prize in Physiology or Medicine in 1937 for his discovery and isolation of vitamin C in 1928.",
        ),
    ]

    source_ids = []
    for title, url, domain, published_date, snippet in sources_data:
        cursor.execute(
            "INSERT INTO Sources (title, url, domain, published_date, snippet) VALUES (?, ?, ?, ?, ?)",
            (title, url, domain, published_date, snippet),
        )
        source_ids.append(cursor.lastrowid)

    s1, s2, s3 = source_ids

    # --- Claim_Evidence ---
    # Claim a (isolated in 1928) — supported by Vitamin C article and Albert Szent-Györgyi article
    cursor.execute(
        "INSERT INTO Claim_Evidence (claim_id, source_id, stance, relevance_note) VALUES (?, ?, ?, ?)",
        (claim_ids[0], s1, "Supporting", "Wikipedia article on Vitamin C confirms the discovery date."),
    )
    cursor.execute(
        "INSERT INTO Claim_Evidence (claim_id, source_id, stance, relevance_note) VALUES (?, ?, ?, ?)",
        (claim_ids[0], s3, "Supporting", "Biography confirms Albert Szent-Györgyi isolated vitamin C in 1928."),
    )

    # Claim b (reduces duration by 8%) — supported by Vitamin C and Common cold articles
    cursor.execute(
        "INSERT INTO Claim_Evidence (claim_id, source_id, stance, relevance_note) VALUES (?, ?, ?, ?)",
        (claim_ids[1], s1, "Supporting", "Vitamin C article references Cochrane review findings on cold duration."),
    )
    cursor.execute(
        "INSERT INTO Claim_Evidence (claim_id, source_id, stance, relevance_note) VALUES (?, ?, ?, ?)",
        (claim_ids[1], s2, "Supporting", "Common cold article discusses vitamin C supplementation effects."),
    )

    # Claim c (megadoses prevent colds) — contradicted
    cursor.execute(
        "INSERT INTO Claim_Evidence (claim_id, source_id, stance, relevance_note) VALUES (?, ?, ?, ?)",
        (claim_ids[2], s1, "Contradicting", "Vitamin C article notes megadose prevention claims are not supported."),
    )
    cursor.execute(
        "INSERT INTO Claim_Evidence (claim_id, source_id, stance, relevance_note) VALUES (?, ?, ?, ?)",
        (claim_ids[2], s2, "Contradicting", "Common cold article states that vitamin C does not prevent colds."),
    )

    # Claim d (RDA 65-90 mg) — supported
    cursor.execute(
        "INSERT INTO Claim_Evidence (claim_id, source_id, stance, relevance_note) VALUES (?, ?, ?, ?)",
        (claim_ids[3], s1, "Supporting", "Vitamin C article lists recommended dietary allowances consistent with the claim."),
    )

    # Claims e and f are opinion/hypothesis — no evidence links needed, but we can add neutral ones
    cursor.execute(
        "INSERT INTO Claim_Evidence (claim_id, source_id, stance, relevance_note) VALUES (?, ?, ?, ?)",
        (claim_ids[4], s1, "Neutral", "Vitamin C article discusses immune function but does not rank nutrients."),
    )
    cursor.execute(
        "INSERT INTO Claim_Evidence (claim_id, source_id, stance, relevance_note) VALUES (?, ?, ?, ?)",
        (claim_ids[5], s1, "Neutral", "Vitamin C article mentions ongoing research but does not confirm future findings."),
    )

    # --- Analysis_Results ---
    cursor.execute(
        "INSERT INTO Analysis_Results (media_id, total_claims, supported_count, contradicted_count, mixed_count, insufficient_count, opinion_count) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (media_id, 6, 3, 1, 0, 0, 2),
    )

    conn.commit()
    conn.close()
