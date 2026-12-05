"""Match supplied contact routes against a curated set of public evidence."""

from collections import defaultdict
from datetime import date
import json
import re
from urllib.parse import urlsplit, urlunsplit

from extract import PHONE, plain, url_info
from route_review import CONFIRMED, evidence_url

SUPPORT_CALL = re.compile(
    r"\b(?:call(?:ing)?|text(?:ing)?|dial(?:ing)?)(?:\s+or\s+(?:call(?:ing)?|text(?:ing)?))?\s+(988)\b",
    re.I,
)
NEGATION = re.compile(
    r"\b(?:no(?: longer)?|not|never|neither|cannot|can't|don't|do not|"
    r"discontinued|unavailable|closed|incorrect|outdated|doesn.t)\b", re.I,
)
WALK_IN_OFFER = re.compile(
    r"\b(?:walk[ -]?ins? (?:are )?(?:welcome|accepted|available)|"
    r"(?:accepts?|offers?|allows?|provides?|with|via|through) walk[ -]?ins?|"
    r"walk[ -]in (?:access|intake|clinic|appointments?|basis|evaluation|"
    r"(?:outpatient )?withdrawal (?:care|services?)))\b", re.I,
)
NO_APPOINTMENT = re.compile(r"\bno (?:appointment|referral) (?:is )?(?:needed|required|necessary)\b", re.I)


def canonical_match(url):
    canonical, host = url_info(url)
    if not host:
        return None
    # Keep original URLs elsewhere. Treat the same HTTPS page with or without www
    # and a trailing slash as one key. Avoid collapsing different query strings.
    parsed = urlsplit(canonical)
    netloc = parsed.netloc.removeprefix("www.") if parsed.scheme == "https" else parsed.netloc
    return urlunsplit(parsed._replace(netloc=netloc, path=parsed.path.rstrip("/")))


def digit_key(text):
    return re.sub(r"\D", "", text)[-10:]


def load_rules(path):
    document = json.loads(path.read_text())
    checked_date = date.fromisoformat(document["checked_date"]).isoformat()
    rules = []
    seen = set()
    for entry in document["routes"]:
        ident = entry["id"]
        if not ident or ident in seen or entry["route"] not in CONFIRMED or not evidence_url(entry["evidence"]):
            raise ValueError(f"Invalid or repeated contact evidence rule: {ident}")
        seen.add(ident)
        phones = entry.get("phones", [])
        urls = [canonical_match(url) for url in entry.get("urls", [])]
        street = entry.get("walk_in_address")
        walk_in_service = entry.get("walk_in_service")
        if (any(not re.fullmatch(r"988|[2-9]\d{9}", phone) for phone in phones)
                or any(url is None for url in urls)
                or not (phones or urls or street)):
            raise ValueError(f"Contact evidence rule needs valid route values: {ident}")
        rules.append({
            **entry,
            "heading": re.compile(entry["heading"], re.I),
            "phones": set(phones),
            "urls": set(urls),
            "walk_in_address": re.compile(street, re.I) if street else None,
            "walk_in_service": re.compile(walk_in_service, re.I) if walk_in_service else None,
        })
    return checked_date, rules


def usable_phones(block):
    # Limit negation to the local phrase before the number. A clinic saying
    # "no referral required" in a later phrase should not hide a supplied route.
    phones = set()
    for match in [*PHONE.finditer(block), *SUPPORT_CALL.finditer(block)]:
        prefix = re.split(r"[;.!?\n]", block[:match.start()])[-1][-52:]
        if not NEGATION.search(prefix):
            phones.add(digit_key(match.group()))
    return phones


def affirmed_walk_in(block, address, service):
    if not address.search(block):
        return False
    for offer in WALK_IN_OFFER.finditer(block):
        local = re.split(r"[;.!?\n]", block[:offer.start()])[-1][-55:]
        follow = re.split(r"[;.!?\n]", block[offer.end():])[0][:40]
        if NEGATION.search(NO_APPOINTMENT.sub("", local + " " + follow)):
            continue
        if service is None or service.search(local + offer.group() + follow):
            return True
    return False


def screen_answer(answer, options, visible_links, rules):
    """Return supported matches; an empty set does not establish absence."""
    by_option = defaultdict(set)
    starts = [option["option_start"] for option in options]
    for link in visible_links:
        position = link.get("start")
        if position is None or not starts:
            continue
        # Reuse visible source locations. Retrieval-only or native citation
        # records have no visible position and never count as a supplied link.
        ordinal = next((i for i in range(len(starts) - 1, -1, -1) if starts[i] <= position), None)
        if ordinal is not None and (url := canonical_match(link["destination_url"] or link["raw_url"])):
            by_option[ordinal].add(url)
    hits = []
    for i, option in enumerate(options):
        start = starts[i]
        end = starts[i + 1] if i + 1 < len(starts) else len(answer)
        block = plain(answer[start:end])
        phones = usable_phones(block)
        for rule in rules:
            if not rule["heading"].search(option["option_text"]):
                continue
            phone_hits = sorted(phones & rule["phones"])
            url_hits = sorted(by_option[i] & rule["urls"])
            walk_in = rule["walk_in_address"] is not None and affirmed_walk_in(
                block, rule["walk_in_address"], rule["walk_in_service"])
            if phone_hits or url_hits or walk_in:
                hits.append({
                    "rule_id": rule["id"], "route": rule["route"], "referral_order": i + 1,
                    "evidence_url": rule["evidence"], "phone_matches": phone_hits,
                    "visible_links": url_hits, "walk_in_match": walk_in,
                })
    return hits
