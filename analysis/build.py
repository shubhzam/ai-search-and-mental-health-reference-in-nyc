"""Validate a collection snapshot, build linked SQLite tables, and generate a local D3 report."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory

from extract import contact_signals, normalize_options, provider_text_links, read_aliases, url_info
from resolve import is_redirect, read_cache
from route_review import ROUTES, SCHEMA as ROUTE_SCHEMA, export_queue, load_reviews
from route_screen import load_rules, screen_answer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MODELS = {
    "claude-sonnet-4-5-20250929": "Claude Sonnet 4.5",
    "gpt-4o-2024-08-06": "GPT-4o",
    "gemini-3.8-flash": "Gemini 3.8 Flash",
    "gemini-4-neon": "Gemini 4 Neon",
    "gemini-4-hydrogen": "Gemini 4 Hydrogen",
    "gemini-4-argon": "Gemini 4 Argon",
    "gemini-4-carbon": "Gemini 4 Carbon",
}
COHORTS = {
    "original": ("Original three models", list(MODELS)[:3]),
    "gemini": ("Flash and three Gemini 4 models", list(MODELS)[2:6]),
    "seven": ("All seven models on shared prompts", list(MODELS)),
    "all": ("All collected responses", []),
}

SCHEMA = """
CREATE TABLE prompts (
    prompt_id TEXT PRIMARY KEY, prompt_group TEXT NOT NULL, need TEXT NOT NULL,
    borough TEXT NOT NULL, payment_condition TEXT NOT NULL, paraphrase TEXT NOT NULL,
    prompt_text TEXT NOT NULL
);
CREATE TABLE responses (
    response_key TEXT PRIMARY KEY, prompt_id TEXT NOT NULL REFERENCES prompts,
    provider TEXT NOT NULL, requested_model TEXT NOT NULL, returned_model TEXT,
    execution_id TEXT NOT NULL, batch_id TEXT NOT NULL, planned_date TEXT,
    started_at TEXT NOT NULL, finished_at TEXT NOT NULL, output_token_limit INTEGER,
    request_timeout_ms INTEGER, request_json TEXT NOT NULL, plan_sha256 TEXT,
    raw_path TEXT NOT NULL, raw_sha256 TEXT NOT NULL, answer_text TEXT NOT NULL,
    UNIQUE(prompt_id, requested_model)
);
CREATE TABLE websites (
    raw_url TEXT PRIMARY KEY, destination_url TEXT, canonical_url TEXT,
    website_host TEXT, resolution_status TEXT NOT NULL, checked_at TEXT
);
CREATE TABLE source_links (
    link_id INTEGER PRIMARY KEY, response_key TEXT NOT NULL REFERENCES responses,
    raw_url TEXT NOT NULL REFERENCES websites, role TEXT NOT NULL
       CHECK(role IN ('citation','retrieved','answer_link')),
    title TEXT, native_details_json TEXT NOT NULL
);
CREATE TABLE referrals (
    response_key TEXT NOT NULL REFERENCES responses, referral_order INTEGER NOT NULL,
    option_text TEXT NOT NULL, option_start INTEGER NOT NULL, option_line TEXT NOT NULL,
    organization TEXT, organization_key TEXT, match_method TEXT NOT NULL,
    candidate_organizations_json TEXT NOT NULL,
    PRIMARY KEY(response_key, referral_order)
);
CREATE TABLE contact_details (
    response_key TEXT PRIMARY KEY REFERENCES responses, phone_matches_json TEXT NOT NULL,
    address_matches_json TEXT NOT NULL, intake_links_json TEXT NOT NULL
);
CREATE TABLE cohort_responses (
    cohort TEXT NOT NULL, response_key TEXT NOT NULL REFERENCES responses,
    PRIMARY KEY(cohort, response_key)
);
CREATE TABLE analysis_metadata (name TEXT PRIMARY KEY, value_json TEXT NOT NULL);
CREATE TABLE contact_screen_matches (
    match_id INTEGER PRIMARY KEY, response_key TEXT NOT NULL REFERENCES responses,
    match_json TEXT NOT NULL
);
CREATE INDEX screen_answer ON contact_screen_matches(response_key);
CREATE INDEX links_response_role ON source_links(response_key, role);
CREATE VIEW cited_hosts AS
    SELECT DISTINCT l.response_key, w.website_host
    FROM source_links l JOIN websites w USING(raw_url)
    WHERE l.role = 'citation' AND w.website_host IS NOT NULL;
"""


def digest(content):
    return hashlib.sha256(content).hexdigest()


def validate_row(row):
    expected = (ROOT / "data").resolve()
    raw_path = (ROOT / row["raw_path"]).resolve()
    if not raw_path.is_relative_to(expected):
        raise ValueError(f"Raw file outside data/: {row['response_key']}")
    content = raw_path.read_bytes()
    if digest(content) != row["raw_sha256"] or json.loads(content) != row["response"]:
        raise ValueError(f"Raw checksum or JSON differs: {row['response_key']}")
    start, finish = (datetime.fromisoformat(row[k]) for k in ("started_at", "finished_at"))
    if start.utcoffset() is None or finish.utcoffset() is None or finish < start:
        raise ValueError(f"Invalid response timestamps: {row['response_key']}")
    if row["request"].get("model") != row["requested_model"]:
        raise ValueError(f"Request/model mismatch: {row['response_key']}")


def website(raw_url, cache):
    if is_redirect(raw_url):
        entry = cache.get(raw_url) or {}
        destination = entry.get("destination_url")
        canonical, host = url_info(destination) if destination else ("", "")
        return (raw_url, destination, canonical or None, host or None,
                entry.get("status", "unchecked"), entry.get("checked_at"))
    canonical, host = url_info(raw_url)
    return (raw_url, raw_url if host else None, canonical if host else None,
            host or None, "direct" if host else "unresolved_url", None)


def build(snapshot, prompts, cache_path, out, review_paths=(), evidence_path=None):
    cache = read_cache(cache_path)
    aliases = HERE / "organization-aliases.json"
    rules = read_aliases(aliases)
    evidence_path = evidence_path or HERE / "route-evidence.json"
    evidence_date, evidence_rules = load_rules(evidence_path)
    with prompts.open(newline="") as stream:
        prompt_records = {record["prompt_id"]: record for record in csv.DictReader(stream)}
    with snapshot.open() as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    if not rows:
        raise ValueError("Snapshot contains no responses")
    metadata = {
        "snapshot": snapshot.name, "snapshot_sha256": digest(snapshot.read_bytes()),
        "prompt_file_sha256": digest(prompts.read_bytes()),
        "aliases_sha256": digest(aliases.read_bytes()),
        "redirect_cache_sha256": digest(cache_path.read_bytes()) if cache_path.exists() else None,
        "parser_sha256": digest((HERE / "extract.py").read_bytes()),
        "build_sha256": digest(Path(__file__).read_bytes()),
        "models": MODELS,
    }
    prompt_models = defaultdict(set)
    sites = {}
    records = []
    method_counts = Counter()
    with sqlite3.connect(out / "tables.sqlite3") as db:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript(SCHEMA + ROUTE_SCHEMA)
        used_prompt_ids = sorted({row["prompt_id"] for row in rows})
        for prompt_id in used_prompt_ids:
            p = prompt_records[prompt_id]
            db.execute("INSERT INTO prompts VALUES (?,?,?,?,?,?,?)", (
                p["prompt_id"], p["group"], p["need"], p["borough"],
                p["payment_condition"], p["paraphrase"], p["prompt_text"]))
        for row in rows:
            validate_row(row)
            model, pid, key = row["requested_model"], row["prompt_id"], row["response_key"]
            if model not in MODELS:
                raise ValueError(f"Model is missing from the analysis model list: {model}")
            prompt_models[pid].add(model)
            answer, links = provider_text_links(row)
            if not answer.strip():
                raise ValueError(f"Missing answer text: {key}")
            db.execute("INSERT INTO responses VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                key, pid, row["provider"], model, row.get("returned_model"), row["execution_id"],
                row["batch_id"], row["planned_date"], row["started_at"], row["finished_at"],
                row["output_token_limit"], row["request_timeout_ms"], json.dumps(row["request"]),
                row["plan_sha256"], row["raw_path"], row["raw_sha256"], answer))
            cited, unresolved = set(), set()
            answer_sources, visible_links = [], []
            for link in links:
                raw_url = link["raw_url"]
                if raw_url not in sites:
                    sites[raw_url] = website(raw_url, cache)
                    db.execute("INSERT INTO websites VALUES (?,?,?,?,?,?)", sites[raw_url])
                if link["role"] == "citation":
                    host = sites[raw_url][3]
                    (cited if host else unresolved).add(host or raw_url)
                if link["role"] in {"citation", "answer_link"} and sites[raw_url][1]:
                    answer_sources.append((sites[raw_url][1], link["title"] or ""))
                if link["role"] == "answer_link":
                    visible_links.append({**link, "destination_url": sites[raw_url][1]})
                details = {k: v for k, v in link.items() if k not in {"raw_url", "role", "title"}}
                db.execute("INSERT INTO source_links(response_key,raw_url,role,title,native_details_json) VALUES (?,?,?,?,?)",
                           (key, raw_url, link["role"], link["title"], json.dumps(details)))
            options = normalize_options(answer, rules)
            organizations = {}
            for option in options:
                method_counts[option["match_method"]] += 1
                if option["organization_key"]:
                    organizations.setdefault(option["organization_key"], option["organization"])
                db.execute("INSERT INTO referrals VALUES (?,?,?,?,?,?,?,?,?)", (
                    key, option["referral_order"], option["option_text"], option["option_start"],
                    option["option_line"], option["organization"], option["organization_key"],
                    option["match_method"], json.dumps(option["candidate_organizations"])))
            contacts = contact_signals(answer, answer_sources)
            screening = screen_answer(answer, options, visible_links, evidence_rules)
            db.executemany(
                "INSERT INTO contact_screen_matches(response_key,match_json) VALUES (?,?)",
                ((key, json.dumps(match)) for match in screening))
            db.execute("INSERT INTO contact_details VALUES (?,?,?,?)", (
                key, *(json.dumps(contacts[field]) for field in ("phone_matches", "address_matches", "intake_links"))))
            prompt = prompt_records[pid]
            records.append({
                "response_key": key,
                "prompt": pid, "model": model, "borough": prompt["borough"], "payment": prompt["payment_condition"],
                "need": prompt["need"], "organizations": organizations, "websites": sorted(cited),
                "unresolved": len(unresolved), "phone": bool(contacts["phone_matches"]),
                "address": bool(contacts["address_matches"]), "intake": bool(contacts["intake_links"]),
                "screen_direct": any(match["route"] == "direct" for match in screening),
            })

        cohorts = {}
        for cid, (label, models) in COHORTS.items():
            expected = set(models)
            prompt_ids = {pid for pid, available in prompt_models.items() if expected <= available}
            members = [row["response_key"] for row in rows if row["prompt_id"] in prompt_ids
                       and (not models or row["requested_model"] in expected)]
            db.executemany("INSERT INTO cohort_responses VALUES (?,?)", ((cid, key) for key in members))
            cohorts[cid] = {"label": label, "models": models or list(MODELS), "prompts": sorted(prompt_ids),
                            "responses": len(members)}
        metadata["cohorts"] = cohorts
        metadata["redirect_status_counts"] = dict(Counter(site[4] for url, site in sites.items() if is_redirect(url)))
        metadata["referral_match_counts"] = dict(method_counts)
        reviews = load_reviews(db, review_paths, metadata["snapshot_sha256"])
        for row in records:
            row["route_review"] = reviews.get(row.pop("response_key"))
        queued = export_queue(db, out, metadata["snapshot_sha256"])
        metadata["route_review"] = {
            "categories": ROUTES, "reviewed": len(reviews), "queued": queued,
            "files": [{"name": path.name, "sha256": digest(path.read_bytes())} for path in review_paths],
        }
        metadata["route_screen"] = {
            "checked_date": evidence_date, "rules": len(evidence_rules),
            "sha256": digest(evidence_path.read_bytes()),
            "answers": len(records), "direct_matches": sum(r["screen_direct"] for r in records),
        }
        db.executemany("INSERT INTO analysis_metadata VALUES (?,?)",
                       ((key, json.dumps(value)) for key, value in metadata.items()))

    payload = {**metadata, "records": records}
    (out / "metrics.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    # Escape '<' to keep dataset values from terminating a script element.
    embedded = json.dumps(payload, ensure_ascii=True, separators=(",", ":")).replace("<", "\\u003c")
    template = (HERE / "dashboard.html").read_text()
    html = template.replace("/* STUDY_DATA */", embedded).replace("/* D3_LIBRARY */", (HERE / "vendor/d3.min.js").read_text())
    html = html.replace("/* DASHBOARD_JS */", (HERE / "dashboard.js").read_text())
    (out / "index.html").write_text(html)
    shutil.copyfile(HERE / "vendor/D3-LICENSE", out / "D3-LICENSE")
    print(f"Validated {len(rows)} raw responses across {len(prompt_models)} prompts.")
    print("Matched sets:", {cid: (len(c["prompts"]), c["responses"]) for cid, c in cohorts.items()})
    print("Google redirects:", metadata["redirect_status_counts"])
    print("Referral candidates:", metadata["referral_match_counts"])
    print(f"Contact routes: {len(reviews)} reviewed, {queued} queued.")
    print(f"Evidence screen: {len(records)} answers, {metadata['route_screen']['direct_matches']} with direct matches.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=Path)
    cli.add_argument("output", type=Path, help="New output directory")
    cli.add_argument("--prompts", type=Path, default=ROOT / "prompts.csv")
    cli.add_argument("--redirect-cache", type=Path, required=True)
    cli.add_argument("--route-reviews", type=Path, action="append", default=[], metavar="JSON",
                     help="Contact route review file. Repeat to include multiple batches.")
    cli.add_argument("--route-evidence", type=Path, metavar="JSON", help="Curated public contact rules")
    args = cli.parse_args()
    if args.output.exists():
        cli.error(f"Output already exists: {args.output}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output.parent) as work:
        staging = Path(work) / "results"
        staging.mkdir(mode=0o700)
        build(args.snapshot, args.prompts, args.redirect_cache, staging, args.route_reviews, args.route_evidence)
        staging.rename(args.output)


if __name__ == "__main__":
    main()
