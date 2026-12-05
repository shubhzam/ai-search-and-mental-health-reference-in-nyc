"""Join contact route reviews to the frozen collection and export the remaining queue."""

from datetime import date
import json
import sqlite3
from urllib.parse import urlsplit

ROUTES = {
    "direct": "Verified intake for a named service",
    "general": "General scheduling",
    "navigation": "Help finding care or enrolling",
    "unclear": "Unconfirmed or incomplete route",
    "missing": "No practical route identified",
}
CONFIRMED = {"direct", "general", "navigation"}

SCHEMA = """
CREATE TABLE route_reviews (
    response_key TEXT PRIMARY KEY REFERENCES responses,
    route TEXT NOT NULL CHECK (route IN ('direct','general','navigation','unclear','missing')),
    checked_date TEXT NOT NULL,
    notes TEXT NOT NULL,
    evidence_urls_json TEXT NOT NULL,
    review_file TEXT NOT NULL
);
"""


def evidence_url(url):
    if not isinstance(url, str):
        return False
    try:
        parts = urlsplit(url)
        return bool(parts.scheme in {"http", "https"} and parts.hostname
                    and not parts.username and not parts.password)
    except ValueError:
        return False


def load_reviews(db, paths, snapshot_sha256):
    labels = {}
    for path in paths:
        document = json.loads(path.read_text())
        if document["snapshot_sha256"] != snapshot_sha256:
            raise ValueError(f"{path.name}: review belongs to a different snapshot")
        checked_date = date.fromisoformat(document["checked_date"]).isoformat()
        for review in document["reviews"]:
            key = review["response_key"]
            if key in labels:
                raise ValueError(f"Duplicate route review for {key}")
            expected = db.execute("""
                SELECT r.raw_sha256, r.prompt_id, r.requested_model
                FROM responses r WHERE r.response_key = ?
                """, (key,)).fetchone()
            if expected != (review["raw_sha256"], review["prompt_id"], review["model"]):
                raise ValueError(f"Route review does not match its saved answer: {key}")
            route, notes, evidence = review["route"], review["notes"], review["evidence_urls"]
            if route not in ROUTES or not isinstance(notes, str) or not notes.strip():
                raise ValueError(f"Route review needs a recognized label and notes: {key}")
            if not isinstance(evidence, list) or not all(evidence_url(url) for url in evidence):
                raise ValueError(f"Invalid route review evidence links: {key}")
            if route in CONFIRMED and not evidence:
                raise ValueError(f"A confirmed route needs an evidence link: {key}")
            db.execute("INSERT INTO route_reviews VALUES (?,?,?,?,?,?)",
                       (key, route, checked_date, notes, json.dumps(evidence), path.name))
            labels[key] = route
    return labels


def export_queue(db, out, snapshot_sha256):
    db.row_factory = sqlite3.Row
    queue = db.execute("""
        SELECT r.response_key, r.prompt_id, r.requested_model AS model, r.raw_sha256,
               r.answer_text, p.prompt_text, p.borough, p.payment_condition, p.need,
               d.intake_links_json
        FROM responses r
        JOIN prompts p USING (prompt_id)
        JOIN contact_details d USING (response_key)
        LEFT JOIN route_reviews v USING (response_key)
        WHERE v.response_key IS NULL
        ORDER BY EXISTS (SELECT 1 FROM cohort_responses c
            WHERE c.cohort = 'gemini' AND c.response_key = r.response_key) DESC,
            r.prompt_id, r.requested_model
        """).fetchall()
    with (out / "route-review-queue.jsonl").open("w") as stream:
        for record in queue:
            item = dict(record)
            item["snapshot_sha256"] = snapshot_sha256
            item["detected_intake_links"] = json.loads(item.pop("intake_links_json"))
            item["cohorts"] = [row[0] for row in db.execute("""
                SELECT cohort FROM cohort_responses WHERE response_key = ? ORDER BY cohort
                """, (item["response_key"],))]
            item["screen_matches"] = [json.loads(row[0]) for row in db.execute("""
                SELECT match_json FROM contact_screen_matches WHERE response_key = ? ORDER BY match_id
                """, (item["response_key"],))]
            item["visible_links"] = [dict(row) for row in db.execute("""
                SELECT DISTINCT l.raw_url, w.destination_url, l.title
                FROM source_links l JOIN websites w USING (raw_url)
                WHERE l.response_key = ? AND l.role = 'answer_link'
                ORDER BY l.raw_url, l.title
                """, (item["response_key"],))]
            json.dump(item, stream, ensure_ascii=False)
            stream.write("\n")
    db.row_factory = None
    return len(queue)
