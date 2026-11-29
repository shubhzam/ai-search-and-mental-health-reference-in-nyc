# NYC referral study collection results

The study compares `gemini-3.8-flash`, `claude-sonnet-4-5-20250929`, and `gpt-4o-2024-08-06` on the same prompts using live search and the shared study instruction. The original requests used a 2,200-token output limit. The Gemini retry and evening Gemini requests used 8,192. Actual collection occurred outside the originally proposed morning window.

## November 10, 2026 · 10:05 PM to 10:12 PM EST

10 fully matched prompts. 30 complete responses with verified live-search evidence and matching raw-file checksums. 30 planned responses in this batch.

Status counts: passed 30.

| Provider | Passed | Estimated batch cost |
|---|---:|---:|
| Gemini | 10 | $0.5848 |
| Anthropic | 10 | $0.7963 |
| OpenAI | 10 | $0.5835 |

Fully matched prompt IDs: `g-118`, `g-315`, `g-437`, `g-217`, `g-249`, `g-446`, `g-271`, `g-287`, `g-321`, `g-100`.

## November 11, 2026 · 01:26 PM to 01:28 PM EST

One fully matched prompt and five complete responses with verified live-search evidence and matching raw-file checksums. The batch planned 30 responses.

Five responses passed. Gemini returned `MAX_TOKENS` for `g-290` and omitted the answer-token count. The runner stopped, leaving 24 requests pending. The original raw response is saved locally, and the full $0.50 reservation is now recorded as a provisional charge against the budget. Actual billing for that attempt remains unconfirmed.

| Provider | Passed | Estimated batch cost |
|---|---:|---:|
| Gemini | 1 | $0.0653 |
| Anthropic | 2 | $0.1269 |
| OpenAI | 2 | $0.1153 |

Fully matched prompt IDs: `g-452`.

At 5:01 p.m. EST, a single manual Gemini retry completed `g-290` with two observed searches and a verified raw response. It used the same prompt and search settings with an 8,192-token output limit. The estimated retry cost was $0.0353. This brings November 11 to two fully matched prompts and six complete responses. The `g-290` comparison used different output limits across providers.

## November 11 evening continuation

Actual collection ran from 09:44:38 PM to 09:50:05 PM EST.

The continuation selected the eight untouched prompts from the November 11 assignment. Gemini used 8,192 output tokens. Claude and OpenAI used 2,200. All three used the same study prompt and live search settings.

Outcomes across 24 planned requests: 24 passed.

| Provider | Verified complete responses | Estimated cost |
|---|---:|---:|
| Gemini | 8 | $0.4859 |
| Anthropic | 8 | $0.6599 |
| OpenAI | 8 | $0.4668 |

8 fully matched prompts in this continuation. Prompt IDs: `g-114`, `g-253`, `g-225`, `g-423`, `g-125`, `g-144`, `g-358`, `g-018`.

## November 12–13 original study completion

November 12 added 36 responses for its scheduled assignments and 36 more that evening for the November 13 assignments. The November 13 morning closeout filled the 12 outstanding November 10 and 11 assignments. The saved records include actual UTC timestamps and planned dates.

All 144 original assignments are verified, with 48 complete responses per provider and 48 fully matched prompts.

## November 13 supplemental batch

Collected 05:43 PM to 05:52 PM EST. The batch used the next 12 unused prompts in the deterministic borough and payment ordering, with three prompts per payment condition. Gemini used an 8,192-token output limit, and Anthropic and OpenAI used 2,200. All requests used the shared study instruction and live search.

12 fully matched prompts. Outcomes across 36 planned supplemental requests: 36 passed.

Prompt IDs: `g-080`, `g-219`, `g-162`, `g-006`, `g-333`, `g-172`, `g-415`, `g-252`, `g-104`, `g-182`, `g-426`, `g-205`.

| Provider | Verified complete responses | Estimated batch cost |
|---|---:|---:|
| Gemini | 12 | $0.7685 |
| Anthropic | 12 | $0.8950 |
| OpenAI | 12 | $0.7024 |

## November 14 supplemental batch

Collected 10:40 AM to 10:40 AM EST. The batch used the next 12 unused prompts in the deterministic borough and payment ordering, with three prompts per payment condition. Gemini used an 8,192-token output limit, and Anthropic and OpenAI used 2,200. All requests used the shared study instruction and live search.

Anthropic rejected the first request with a low API credit balance error. The runner saved the error response locally and stopped. The remaining 35 requests were pending when that batch stopped. The original reservation was later moved to a $0.50 provisional charge, and Claude collection resumed after credentials were updated.

Prompt IDs: `g-356`, `g-019`, `g-021`, `g-335`, `g-068`, `g-148`, `g-035`, `g-052`, `g-140`, `g-160`, `g-046`, `g-062`.

| Provider | Verified complete responses | Estimated batch cost |
|---|---:|---:|
| Gemini | 0 | $0.0000 |
| Anthropic | 0 | $0.0000 |
| OpenAI | 0 | $0.0000 |

## November 17–18 supplemental collection

The November 17 morning run saved 24 complete Gemini and OpenAI responses. Claude catch-up saved 12 complete responses that evening, including the retry for `g-356`. November 18 added 36 complete responses across 12 more prompts. Together these runs added 24 fully matched prompts.

## Verified inventory and storage

The November 29 PostgreSQL/raw-file audit verified all 754 raw response files against stored checksums and parsed database response JSON. The database contains 737 collection attempts and 17 pilot attempts, including 726 complete collection responses. Pilot responses are counted separately. PostgreSQL uses the persistent project_postgres-data Docker volume. Migration 002 and the historical import have been applied locally, and live collection persists directly to PostgreSQL and data/live/.

| Model | Complete collection responses |
|---|---:|
| Gemini 3.8 Flash | 200 |
| Claude Sonnet 4.5 | 188 |
| GPT-4o | 168 |
| Gemini 4 Carbon | 26 |
| Gemini 4 Neon | 48 |
| Gemini 4 Hydrogen | 48 |
| Gemini 4 Argon | 48 |

The original panel has 168 fully matched prompts out of the 200-prompt target. Twelve Claude and 32 OpenAI responses remain missing. Neon, Hydrogen and Argon share 48 existing questions; Carbon shares 26 of those. These additional model responses do not fill the original-model gaps.

## November 19–20 collection

November 19 added 36 complete responses across 12 prompts. November 20 added nine responses across three prompts, followed by three single-prompt runs. The collection now has 306 complete responses across 102 matched prompts, with 102 successful responses per provider. All 54 new responses have PostgreSQL request and response JSON, usage, raw-file hashes, and actual start/finish timestamps.

OpenAI's valid null error field initially caused one successful response to be classified as unresolved. The parser check was fixed and the stored raw response was reconciled without repeating the provider request. All 19 fake-provider and database tests passed after adding null-error coverage.

The November 20 single-prompt runs used temporary reservations of $0.40 and $0.30. The final single-prompt run used the standard $0.50 reservation with an explicitly authorized operating-threshold override, bounded by the $10 provider cap. These overrides were process-local and are recorded in the saved plans.

## November 21 collection

The morning and evening runs added one unused matched prompt each, g-258 and g-277. All six responses passed and are stored in PostgreSQL with raw files, timestamps, usage, and checksums. The collection now has 312 complete responses across 104 matched prompts, 104 per provider. The final audit checked 331 raw files including pilots and unsuccessful attempts.

The morning run used a disclosed $0.20 reservation. The evening run used the standard $0.50 reservation with the authorized process-local operating-threshold override bounded by the $10 total provider cap. Raw plans record the settings.

## November 22–25 collection and Carbon pilot

Further normal batches expanded the original panel to 200 distinct prompts. OpenAI and Claude later returned explicit credit-balance rejections. Gemini Flash reached 200 complete responses. Saved plans retain the missing original-model assignments for catchup. Actual UTC timestamps distinguish the collection dates.

After approving the documented Carbon plan, the user authorized twelve gemini-4-carbon requests on previously collected questions with an 8,192-token Flash baseline. All twelve passed with visible answers, search evidence, usable token counts, matching requested/returned model identity, and verified database/raw-file persistence. Reopening the completed pilot sent zero new requests. See [the Carbon results](gemini-carbon-pilot/04-results.md).

## Shared provider accounting

The user explicitly removed the application spend limits on November 22 and directed collection to stop on API credit rejection or failure. Subsequent finite batches used that authorization. The default code constant remains $9, while those runs used a recorded process-local override.

Our ledger counts gross search charges before free allowances and includes provisional historical costs. It must not be interpreted as a billing balance. The November 24 Google AI Studio screenshot showed $1.61 in monthly project spend, while the ledger estimated $13.31. The difference was primarily $11.17 in estimated search charges plus a $0.50 provision. The Carbon pilot added about $0.21 in estimated token charges, or $1.11 gross before its search allowance. Actual charges require provider billing reconciliation.

Raw responses, usage records and credentials remain in ignored local storage. Only code, reviewed manifests, tests and summary documentation are published.

## November 25–26 Gemini comparison expansion

Carbon's afternoon and night continuation increased its completed set from 12 to 24. One saved deadline error was retained with a provisional charge and followed by a successful linked retry. The user then explicitly authorized Neon, Hydrogen and Argon to match Carbon's count tonight. Each completed all 24 prompts November 26. Hydrogen retained two partial MAX_TOKENS attempts and completed each on its single linked retry.

The expansion added 72 successful responses across 74 attempts, with estimated token charges of $3.638274 including partials. All new files and database records passed validation, and reopening the saved plans made zero provider calls. See [the paired Gemini 4 results](gemini4-comparison/04-results.md) for model counts, costs, actual timing and limitations.

## November 26 noon run

The user selected twelve new matched prompts on Neon, Hydrogen and Argon only. All 36 requested responses completed and passed the persistence audit. Two Carbon calls that started before the selection arrived were preserved separately; Carbon was then stopped. Two saved Neon deadline errors each received one successful linked retry, with their original accounting provisions retained. Subsequent daily requests used a recorded 180-second timeout, with prompt/search/token settings unchanged. See [the daily results](gemini4-daily/04-results-20261126.md) for scope history, costs, actual timestamps and storage verification.

## November 28 immediate run

The requested one-time scheduled collection was cancelled and replaced by an immediate run on twelve new matched prompts for Neon, Hydrogen and Argon only. All 36 responses passed on their first attempts, bringing the selected models to 48 each and collection totals to 726. All 752 raw files matched PostgreSQL bodies and checksums, with valid new timestamps and no pending reservations. Completed-plan resume made zero provider calls. See [the November 28 results](gemini4-daily/08-results-20261128.md) for timing, usage estimates, storage and verification.

## November 29 stopped run

The next twelve-question Neon/Hydrogen/Argon batch collected zero new answers. The first Neon request returned HTTP 402 for depleted prepaid credits; the shared run stopped before Hydrogen or Argon were called. The saved error and timestamps match PostgreSQL and local checksums. Added explicit HTTP 402 rejection handling and reconciled the one saved error without a new request, leaving no outstanding reservation. Thirty tests passed. All 36 assignments remain pending after funding; complete totals remain 726. See [the stopped-run report](gemini4-daily/10-results-20261129.md) for exact pending IDs and resume records.

The November 29 08:43 EST user-requested retry also received HTTP 402 for depleted prepaid credits. It stopped after one linked Neon attempt without contacting the other models. The second error is preserved in PostgreSQL and local storage; all 754 raw/error files pass verification. No new responses were collected, and no reservations remain.
