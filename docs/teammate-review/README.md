# NYC mental health referral audit

## Rebuild checkpoint

From the repository root, with the handoff archive extracted into the ignored `data/` directory:

```sh
.venv/bin/python analysis/build.py \
  data/analysis/snapshot-20261205-final.jsonl data/analysis/handoff-results \
  --redirect-cache data/analysis/google-redirects.jsonl \
  --route-reviews data/analysis/contact-route-batch3-2026-12-05.json \
  --route-reviews data/analysis/contact-route-followup-2026-12-05.json \
  --route-reviews data/analysis/contact-route-gemini-completion-2026-12-05.json \
  --route-reviews data/analysis/contact-route-pilot-2026-12-05.json
```

Open `data/analysis/handoff-results/index.html` locally. Use a new output directory for subsequent builds. The frozen snapshot bypasses the need to collect new answers, export the database, or resolve redirects again.

The build validated 726 answers across 200 prompts and loaded 192 prior manual reviews. The original matched cohort is 168 prompts and 504 answers. The four-model Gemini cohort is 48 prompts and 192 answers. The seven-model intersection is 26 prompts and 182 answers.
