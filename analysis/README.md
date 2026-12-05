# NYC referral recommendation analysis

The local D3.js dashboard compares saved answers on matched prompts. The SQLite tables preserve each answer, request, citation, extracted referral and contact detail. Generated data lives under the project's ignored `data/analysis/` directory.

## Rebuild the analysis

Start the existing PostgreSQL service if needed. Export successful collection attempts with a read-only query. Use a new snapshot name when rerunning against a changed database. Python 3.13, SQLite in the Python standard library, and curl are sufficient. The dashboard embeds D3 7.9.2 and its data, so the HTML opens offline.

```sh
mkdir -p data/analysis
umask 077
docker compose start postgres
docker compose exec -T postgres psql -X -qAt -v ON_ERROR_STOP=1 -U collector -d collector \
  < analysis/snapshot.sql > data/analysis/study-snapshot.jsonl

uv run --locked python analysis/resolve.py \
  data/analysis/study-snapshot.jsonl data/analysis/google-redirects.jsonl

uv run --locked python analysis/build.py \
  data/analysis/study-snapshot.jsonl data/analysis/recommendation-results \
  --redirect-cache data/analysis/google-redirects.jsonl
```

Open `index.html` in the output folder. `metrics.json` contains the per-answer chart data and cohort definitions. `tables.sqlite3` contains the linked analysis tables. The build validates each raw file and checks its parsed body against the database export. It fails if a prompt/model pair has two successful answers, and publishes an output directory only after the build completes. Supply a new output folder for a fresh build.

The redirect script contacts the Google redirect host and reads the destination header. It caches outcomes and timestamps without fetching the destination pages. The build can reuse that cache offline. Transient network and server failures can be retried explicitly with `--retry-transient`. Keep the cache with the snapshot for reproducibility.

## How to read the measures

| Measure | Definition |
|---|---|
| Organization frequency | Number of answers that list the organization as a recommendation. The parser extracts the main list in order and skips recaps and separately labeled extras where recognized. A generic grouping such as federally qualified health centers remains in the referral table but contributes no named organization. |
| Website frequency | Number of answers citing each website host, counted once per answer. Google redirects use the destination host. The host is lowercased and the leading `www.` is removed. Subdomains are retained. The tables also preserve answer links and retrieved pages with their roles. |
| Referral agreement | Mean Jaccard overlap for model pairs on shared prompts. Divide the number of shared organization keys by the number of distinct keys in either answer, then average over prompts. The dashboard also shows the count with any shared key and the number of pairs scored. A pair needs a named organization in each answer to receive a score. |
| Prompt groups | Counts and per-answer summaries by the prompt's borough, payment condition or clinical need. Group sizes and mixes differ. |
| Contact details | Phone numbers and street addresses detected by text patterns. Intake links are visible links or linked citations whose label or destination path signals intake, booking, appointments, or new patients. The measure uses what the answers supplied and does not establish that a detail is current or usable. |

The curated alias rules unify common organization and branch names for an organization-level comparison. The original label, source line, order and matching method remain in `referrals`. Unmatched and ambiguous labels retain their own normalized text key. That can miss matches between rare variations or between lists that combine several programs in one option. Keep the alias rules under review before using finer comparisons, especially branch-level analyses.

The original comparison uses only prompts answered by Claude Sonnet 4.5, GPT-4o and Gemini 3.8 Flash. The Gemini comparison includes Flash, Neon, Hydrogen and Argon on their common set. The seven-model comparison uses the intersection of all seven models. Choose **All collected responses** to inspect the rest of the dataset, including every Carbon answer. This view includes different prompt mixes across models. Collection dates and request settings are recorded in `responses` and can affect comparisons.

## Review routes into care

Add each review file using a separate `--route-reviews path/to/reviews.json` argument. Use the same frozen snapshot from which the answers were reviewed. The dashboard opens on the four-model Gemini comparison when that cohort has reviews. Coverage includes all answers in the selected comparison. Rates use only prompts reviewed for every model shown.

`route-review-queue.jsonl` contains one row per unreviewed answer across the whole snapshot, with shared Gemini prompts first. Each row has the answer, prompt, visible links, references flagged by the intake link detector, and any automatic matches. To compare models, review every answer in the chosen matched set for a prompt. Open the program's official source to check where each candidate route leads. Apply the same rule to visible links and actionable citations that readers can open.

Record the highest supported route in each answer. A verified intake starts access to a named service through a published contact, an actionable link in the answer, or a confirmed walk-in location with a full address. Use `general` for organization-wide scheduling, `navigation` for help finding a service or enrolling, `unclear` for an incomplete or unconfirmed route, and `missing` when the answer gives no practical route. Mention material conditions in the notes. A contact can lead to a named service even when insurance coverage or appointment availability is unknown.

Save the decisions in a new JSON file with `checked_date` (ISO date), `snapshot_sha256` from the queue, and a `reviews` array. Copy `response_key`, `raw_sha256`, `prompt_id`, and `model` from each queue entry. Add `route` (one of `direct`, `general`, `navigation`, `unclear`, `missing`), `notes`, and an `evidence_urls` array. Confirmed labels require public evidence links. The build checks each decision against the exact saved answer and rejects duplicate reviews. Completed rows appear in the `route_reviews` table and drop out of the next queue.

### Automatic contact screening

Every answer is screened using the dated public evidence catalog in `route-evidence.json`. The rules look for a known service name alongside a matching phone number, a visible link to the verified page, or a confirmed walk-in address with affirmative instructions. The build saves the rule ID, evidence URL, referral order and matched fields in `contact_screen_matches`. You can use `--route-evidence` to provide a different dated catalog. Keep the evidence sources and rule versions with each build.

The dashboard shows exact matches separately from source-by-source reviews. The screen has limited coverage of providers and wording. An unmatched answer may still contain a usable intake route. Citation-only links are eligible for review when available to the reader. The automatic screen checks links in the visible text. The catalog was assembled partly from the reviewed answers, so agreement with those labels describes this sample and cannot establish performance on new answers.

### Tests

```sh
uv run --locked python -m unittest discover -s tests -p 'test_analysis.py' -v
```

The tests cover provider response parsing, redirect handling, exact contact matching, negated instructions, stale review files, evidence requirements, and the separation of automatic matches from review labels. The main README also shows how to run the collection integration tests in disposable PostgreSQL schemas.

## Inspect a result

```sql
SELECT p.borough, f.organization, count(DISTINCT f.response_key) AS answers
FROM referrals f
JOIN responses r USING (response_key)
JOIN prompts p USING (prompt_id)
JOIN cohort_responses c USING (response_key)
WHERE c.cohort = 'original' AND f.organization_key IS NOT NULL
GROUP BY p.borough, f.organization_key, f.organization
ORDER BY p.borough, answers DESC;
```

D3 is bundled with its license in `vendor/`. [D3 documentation](https://d3js.org/getting-started)
