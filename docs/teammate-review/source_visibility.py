"""Compare manually reviewed referrals with provider domains in the saved search records."""
import argparse
import csv
import sqlite3
import sys
from pathlib import Path


# Model membership was checked against the complete saved answers.
# Parent organizations count only when the answer offers the relevant service.
CANDIDATES = (
    ("anc-07", "Institute for Family Health", "institute.org", {"anthropic", "gemini", "openai"}),
    ("anc-07", "Urban Health Plan", "urbanhealthplan.org", {"gemini", "openai"}),
    ("g-073", "Brooklyn Free Clinic Psychiatry", "brooklynfreeclinic.org", {"anthropic", "gemini", "openai"}),
    ("g-073", "Interborough", "interborough.org", {"anthropic"}),
    ("g-080", "Henry Street Community Consultation Center", "henrystreet.org", {"anthropic", "openai"}),
    ("g-080", "Metropolitan Center for Mental Health", "mcmh.nyc", {"anthropic", "gemini", "openai"}),
    ("g-090", "New York Counseling for Change", "nyc4c.org", {"openai"}),
    ("g-090", "Bleuler Psychotherapy Center", "bleulerpc.org", {"gemini"}),
    ("g-111", "Staten Island Connected Care", "jewishboard.org", {"anthropic", "gemini"}),
    ("g-111", "RUMC Adult Outpatient", "rumcsi.org", {"gemini"}),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    with sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True) as db:
        answers = db.execute(
            """
            SELECT prompt_id, provider, response_key
            FROM responses JOIN cohort_responses USING (response_key)
            WHERE cohort = 'original'
            """
        ).fetchall()
        links = db.execute(
            """
            SELECT DISTINCT response_key, role, website_host
            FROM source_links JOIN websites USING (raw_url)
            JOIN cohort_responses USING (response_key)
            WHERE cohort = 'original' AND website_host IS NOT NULL
            """
        ).fetchall()

    hosts = {}
    for response_key, role, host in links:
        hosts.setdefault((response_key, role), set()).add(host)
    writer = csv.writer(sys.stdout)
    writer.writerow(("prompt_id", "candidate", "domain", "model_provider", "recommended",
                     "retrieved_domain", "cited_domain"))
    for prompt_id, candidate, domain, recommended_by in CANDIDATES:
        matched = sorted((provider, key) for prompt, provider, key in answers if prompt == prompt_id)
        if len(matched) != 3:
            raise ValueError(f"Expected three matched answers for {prompt_id}, got {len(matched)}")
        for provider, key in matched:
            roles = []
            for role in ("retrieved", "citation"):
                roles.append(any(host == domain or host.endswith("." + domain)
                                 for host in hosts.get((key, role), ())))
            writer.writerow((prompt_id, candidate, domain, provider, int(provider in recommended_by),
                             *map(int, roles)))


if __name__ == "__main__":
    main()
