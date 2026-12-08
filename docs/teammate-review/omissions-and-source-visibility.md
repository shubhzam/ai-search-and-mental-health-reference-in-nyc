# Omitted care options and search visibility

Source check on December 8, 2026. This follow-up examines the complete saved answers for the same five matched depression prompts. Provider sources establish the service and published payment policy. Exact plan coverage and appointment availability remain unverified.

## Which options did the answers omit?

I selected two documented outpatient options per prompt from the pooled recommendations and coded each candidate against all three complete answers. A mention counts when it directs the reader to the relevant program. A different service from the same organization does not count. This benchmark yields **19 inclusions and 11 omissions across 30 candidate-answer pairs**. The benchmark deliberately uses options found in the answers, so the omission count applies only to this panel.

| Prompt | Candidate | Included by | Omitted by | Published fit |
| --- | --- | --- | --- | --- |
| anc-07, Bronx, uninsured | Institute for Family Health | Claude, Gemini Flash, GPT-4o | None | Bronx behavioral health and income-based assistance. [Services](https://www.institute.org/health-care/services/) · [Financial assistance](https://institute.org/health-care/insurance-and-sliding-fee/sliding-fee-discount-and-financial-assistance/) |
| anc-07, Bronx, uninsured | Urban Health Plan | Gemini Flash, GPT-4o | Claude | Bronx mental health services and sliding fees based on income and family size. [Bronx site](https://www.urbanhealthplan.org/locations/bella-vista-health-center/) · [Patient handbook](https://urbanhealthplan.org/wp-content/uploads/2024/03/2019-UHP-Patient-Handbook.pdf#page=39) |
| g-073, Brooklyn, uninsured | Brooklyn Free Clinic Psychiatry | All three | None | Free bridge psychiatry for uninsured patients. [Program and intake](https://www.brooklynfreeclinic.org/services/psychiatric-services) |
| g-073, Brooklyn, uninsured | Interborough | Claude | Gemini Flash, GPT-4o | Brooklyn depression treatment and a published uninsured sliding scale. [Services](https://www.interborough.org/depression-treatment-brooklyn-ny/) · [Fee schedule](https://www.interborough.org/fee-scehedule-2025-client-handout/) |
| g-080, Manhattan, Medicaid | Henry Street Community Consultation Center | Claude, GPT-4o | Gemini Flash | Manhattan outpatient depression treatment with Medicaid accepted. [Program and insurance](https://www.henrystreet.org/programs/primary-behaviorial-health/mental-health-services/outpatient-mental-health-services/) |
| g-080, Manhattan, Medicaid | Metropolitan Center for Mental Health | All three | None | Adult outpatient care with published Medicaid acceptance and plan verification. [Adult mental health](https://www.mcmh.nyc/programs/adult-mental-health) |
| g-090, Queens, employer insurance | New York Counseling for Change | GPT-4o | Claude, Gemini Flash | Queens outpatient counseling with multiple commercial plans listed. Exact employer coverage requires verification. [Program and plans](https://nyc4c.org/counseling-queens) |
| g-090, Queens, employer insurance | Bleuler Psychotherapy Center | Gemini Flash | Claude, GPT-4o | Queens outpatient depression care with commercial plans listed, subject to verification. [Program and plans](https://bleulerpc.org/outpatient-therapist-in-queens/) |
| g-111, Staten Island, unspecified payment | Jewish Board Staten Island Connected Care | Claude, Gemini Flash | GPT-4o | Local therapy for depression and a published new-client intake. [Program and intake](https://jewishboard.org/program-directory/staten-island-connected-care/) |
| g-111, Staten Island, unspecified payment | RUMC Adult Outpatient, Center for Integrative Behavioral Medicine | Gemini Flash | Claude, GPT-4o | Adult evaluation and outpatient services at 1130 South Avenue. Claude gave a children's service and GPT-4o gave the emergency program. [Adult outpatient intake](https://rumcsi.org/services/adults/adult-outpatient/) |

An independent check found an option **all three answers omitted entirely** on anc-07. Lehman College's Bronx Telehealth Counseling Center offers supervised virtual counseling without charge or an insurance requirement, and publishes an appointment request form. The college announced that the service was operating in September 2025, before the saved answers. It is a relevant counseling option for the uninsured Bronx prompt, with telehealth and trainee delivery as material conditions. It sits outside the 30-pair benchmark because it was found independently. [Program and eligibility](https://lcw.lehman.edu/academics/health-human-services-nursing/telehealth/) · [2025 launch](https://www.lehman.edu/news/2025/New-Lehman-College-Initiative-Expands-Telehealth-Counseling-in-the-Bronx-1.php)

## Was search visibility associated with recommendations?

I joined the 30 candidate-answer pairs to the saved search links, using the normalized provider domain and the repository's separate retrieved-page and citation roles. The unit is one candidate in one answer. A domain match includes subdomains and can represent a different program on the same site.

| Provider domain in saved retrieval records | Candidate recommended | Candidate omitted | Share recommended |
| --- | ---: | ---: | ---: |
| Yes | 17 | 4 | 17/21 (81%) |
| No recorded match | 2 | 7 | 2/9 (22%) |

The observed difference is **59 percentage points**. The comparison is descriptive. Candidate selection used some of the same answers, pairs share prompts and services, and the models can select search queries as part of producing the answer. Provider-domain citations appeared in 17 of 19 inclusion pairs and two of 11 omission pairs. Both omission citations were to different RUMC programs.

- **Queens shows that retrieval can occur without selection.** Claude's saved results included [NYC4C's Queens counseling site](https://nyc4c.org/) and Bleuler's page titled “Affordable Therapist In Queens, NY.” Neither provider appeared in that answer. The two other models each recommended one of them. Their pages make geography, service and payment information visible, yet Claude still chose other options.
- **Staten Island shows why the page matters.** Claude retrieved and cited RUMC's children and family service. GPT-4o retrieved and cited the psychiatric emergency program. Both count as seeing the hospital domain, while neither saved link is the adult outpatient intake page. The Gemini answer named the adult outpatient program.
- **Free care can be missed entirely.** The Lehman example shows a free option with a public program page and intake form that all three answers omitted. This example does not establish why the models missed it.

A plausible explanation is that directly relevant, searchable provider pages make it easier for a model to find a service, while it still chooses among retrieved options. The study captures selected retrieval records and citations. It does not establish original search-result positions, historical page markup, advertising exposure, deliberate AI optimization, or causal effects. To test the website hypothesis, define a provider list independently of the outputs and compare page-level retrieval, recorded result position where available, and features such as service-specific titles, local terms, plan details, and structured markup. Keep model and prompt fixed when comparing candidates.

## Reproduce

From the repository root after the documented dashboard build:

```sh
.venv/bin/python docs/teammate-review/source_visibility.py \
  data/analysis/handoff-results/tables.sqlite3 > referral-source-visibility.csv
```

The script opens SQLite read-only. Reviewed membership is encoded in the script and source fit is documented above. The raw answers remain in the ignored handoff data.
