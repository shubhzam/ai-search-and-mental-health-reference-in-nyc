"""Extract visible text, citation links, and reviewable referral candidates."""

import re
import unicodedata
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlencode, urlsplit, urlunsplit
import json

GOOGLE_REDIRECT = "vertexaisearch.cloud.google.com"
MARKDOWN_LINK = re.compile(r"\[([^\]\n]+)\]\((https?://[^\s<>]+?)\)(?=[\s,.;:!?)\]_*]|$)", re.I)
BARE_URL = re.compile(r"https?://[^\s<>\]\[\")]+|(?<![@\w/])(?:www\.)[\w.-]+\.[a-z]{2,}(?:/[^\s<>\]\[\")]+)?", re.I)
PHONE = re.compile(r"(?<![\w/])(?:\+?1[ .-]?)?(?:\([2-9]\d{2}\)[ .-]?|[2-9]\d{2}[ .-]?)\d{3}[ .-]?\d{4}(?!\w)")
SHORT_PHONE = re.compile(r"\b(?:call|text|dial)(?:\s+or\s+(?:call|text|dial))?\s+(?:[\w]+\s+){0,2}(911|988|311)\b", re.I)
ADDRESS = re.compile(
    r"\b\d{1,5}(?:-\d{1,4})?[A-Z]?[^\S\r\n]+(?:[\w’'.-]+[^\S\r\n]+){1,6}?"
    r"(?:avenue|ave\.?|street|st\.?|road|rd\.?|boulevard|blvd\.?|drive|dr\.?|"
    r"parkway|pkwy\.?|lane|ln\.?|place|pl\.?|terrace|way|court|ct\.?|highway|hwy\.?|"
    r"broadway|concourse|plaza|square)\b|\b\d{1,5}\s+(?:broadway|grand concourse|the bowery)\b",
    re.I,
)
INTAKE = re.compile(
    r"\b(?:intake|appointments?|booking|self[- ]referr?als?|register|registration|new[- ]patients?|"
    r"(?:book|schedule)(?: (?:a|your))? (?:consultation|session|visit))\b",
    re.I,
)
TRACKING = {"fbclid", "gclid", "mc_cid", "mc_eid"}
DOMAIN = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}", re.I)


def url_info(url):
    try:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except ValueError:
        return "", ""
    if parsed.scheme not in {"http", "https"} or not DOMAIN.fullmatch(host) or parsed.username or parsed.password:
        return "", ""
    if host == GOOGLE_REDIRECT:
        return url, ""
    params = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
              if not k.lower().startswith("utm_") and k.lower() not in TRACKING]
    default_port = 443 if parsed.scheme == "https" else 80
    netloc = host if port in (None, default_port) else f"{host}:{port}"
    canonical = urlunsplit((parsed.scheme, netloc, parsed.path or "/", urlencode(params), ""))
    return canonical, host.removeprefix("www.")


def links_in(text):
    covered = []
    for match in MARKDOWN_LINK.finditer(text):
        covered.append(match.span())
        yield match.group(2), match.group(1), match.start(), match.end()
    for match in BARE_URL.finditer(text):
        if any(start <= match.start() < end for start, end in covered):
            continue
        url = match.group().rstrip(".,;:*!?")
        yield url if url.lower().startswith(("http://", "https://")) else f"https://{url}", "", match.start(), match.end()


def provider_text_links(row):
    response, provider = row["response"], row["provider"]
    links, parts = [], []

    def add(role, metadata, **fields):
        url = metadata.get("url") or metadata.get("uri")
        if url:
            links.append({"role": role, "raw_url": url, "title": metadata.get("title"), **fields})

    if provider == "anthropic":
        for block in response["content"]:
            if block["type"] == "text":
                for cite in block.get("citations") or []:
                    add("citation", cite, native_block=len(parts), native=cite)
                parts.append(block["text"])
            elif block["type"] == "web_search_tool_result" and isinstance(block["content"], list):
                for result in block["content"]:
                    add("retrieved", result)
    elif provider == "openai":
        for item in response["output"]:
            if item["type"] == "web_search_call":
                for source in (item.get("action") or {}).get("sources") or []:
                    add("retrieved", source)
            for part in item.get("content") or []:
                if part["type"] == "output_text":
                    for annotation in part.get("annotations") or []:
                        if annotation["type"] == "url_citation":
                            add("citation", annotation, native_block=len(parts), native=annotation)
                    parts.append(part["text"])
    elif provider == "gemini":
        candidate = response["candidates"][0]
        parts = [part["text"] for part in candidate["content"]["parts"]
                 if part.get("text") and not part.get("thought")]
        grounding = candidate.get("groundingMetadata") or {}
        chunks = grounding.get("groundingChunks") or []
        for index, chunk in enumerate(chunks):
            if web := chunk.get("web"):
                add("retrieved", web, chunk_index=index)
        for support in grounding.get("groundingSupports") or []:
            for index in support.get("groundingChunkIndices") or []:
                if not 0 <= index < len(chunks):
                    raise ValueError(f"Invalid grounding index in {row['response_key']}: {index}")
                if web := chunks[index].get("web"):
                    add("citation", web, chunk_index=index, native=support.get("segment") or {})
    else:
        raise ValueError(f"Unknown provider: {provider}")

    # Anthropic splits one answer at citation boundaries, sometimes inside a sentence.
    text = "".join(parts)
    for url, label, start, end in links_in(text):
        add("answer_link", {"url": url, "title": label}, start=start, end=end)
    return text, links


def plain(text):
    text = MARKDOWN_LINK.sub(r"\1", text)
    return re.sub(r"[*_`]", "", text).translate(str.maketrans("‐‑‒–−", "-----")).strip()


LIST = re.compile(r"^\s*(?:#{1,6}\s+)?(?:\d{1,2}[.)]\s+|[•●*+-]\s+)(.+)$")
HEADING = re.compile(r"^\s*#{1,6}\s+(.+)$")
BOLD = re.compile(r"^\*\*(.+?)\*\*(.*)$")
LEADING_BOLD = re.compile(r"^(?:(?:the|many)\s+|(?:call|text)(?:\s+or\s+(?:call|text))?\s+)\*\*", re.I)
RECAP = re.compile(
    r"^(?:(?:quick\s+)?(?:summary|comparison table|at.a.glance|next steps?(?!\s*\())\b|"
    r"to summarize\b|each option provides.*:$|if you(?:'re| are) facing a crisis.*:$|if you need immediate.*:$|"
    r"(?:additional|bonus) (?:general |hotline )?(?:supports?|resources?|options?|mention)\b|"
    r"additionally,.*:$|for immediate support.*:$)", re.I,
)
GENERIC = re.compile(
    r"^(?:(?:sliding.scale clinics at )?federally qualified health centers|"
    r"sliding.scale community health centers|brooklyn mental health clinics|nyc.wide)(?:\b|$)", re.I,
)
CONTEXT = re.compile(
    r"^(?:sources?|website|phone|address|contact|eligibility|cost|insurance|payment|services?(?!\s+program)|location|"
    r"intake|hours|note|important|disclaimer|next steps?|how to|tips?|if you|for more|here are|"
    r"what to|details|call first|check|confirm|before you|please|consider|ask|links?|walk.in|"
    r"financial assistance|access|remember|you can|accepts?|start by|general cost context)(?:\b|\s*[:–—])",
    re.I,
)


def name_key(name):
    name = unicodedata.normalize("NFKC", name).casefold()
    name = re.sub(r"\bthe\s+", "", name)
    return " ".join(re.findall(r"[\w]+", name))


def referral_candidates(text):
    options = []
    first_indent = None
    for match in re.finditer(r"[^\r\n]+", text):
        raw_line = match.group()
        line = raw_line.strip()
        if options and RECAP.match(plain(re.sub(r"^#+\s+", "", line))):
            break
        listed, heading = LIST.match(line), HEADING.match(line)
        if not (listed or heading or line.startswith("**")):
            continue
        body = (listed or heading).group(1) if listed or heading else line
        if listed and LEADING_BOLD.match(body):
            body = body[body.index("**"):]
        bold = BOLD.match(body)
        if bold:
            label = bold.group(1)
            if not listed and not heading and not (
                re.match(r"^\s*\d{1,2}[.)]\s+", label)
                or re.match(r"^\s*(?::|[-–—])", bold.group(2)) or not bold.group(2).strip()
            ):
                continue
            label = re.sub(r"^\s*\d{1,2}[.)]\s+", "", label)
        else:
            if not (heading or listed):
                continue
            label = re.split(r":\s+|\s+[–—-]\s+|\s+such as\s+", body, maxsplit=1, flags=re.I)[0]
            # Without strong formatting, require a short title before a separator.
            if listed and label == body and not re.fullmatch(r"\[[^\]]+\]\(https?://.+\)", body):
                if not label[:1].isupper() or label.endswith(("!", "?")):
                    continue
        label = plain(label).strip(" :–—.-")
        if options and RECAP.match(label):
            break
        if not label or len(label) > 175 or len(label.split()) > 25 or (
            CONTEXT.match(label) and not re.match(r"^next steps\s*\(", label, re.I)
        ):
            continue
        if heading and GENERIC.match(label):
            continue
        if not any(c.isalpha() for c in label) or label.endswith("?"):
            continue
        if listed:
            indent = len(raw_line) - len(raw_line.lstrip())
            if first_indent is not None and indent > first_indent + 1:
                continue
            first_indent = indent if first_indent is None else first_indent
        options.append({"option_text": label, "option_start": match.start(), "option_line": raw_line})
    return options


def read_aliases(path: Path):
    rules = []
    for entry in json.loads(path.read_text()):
        rules.append((entry["organization"], re.compile(entry["pattern"], re.I)))
    return rules


def normalize_options(text, rules):
    candidates = referral_candidates(text)
    recognized = []
    for index, row in enumerate(candidates, 1):
        name = row["option_text"]
        matches = [org for org, pattern in rules if pattern.search(name)]
        if "NYC Health + Hospitals" in matches:
            # Facility and system aliases belong to one parent reporting entity.
            matches = [org for org in matches if org != "NYC Care"]
        if "NYC 988" in matches:
            matches = [org for org in matches if org != "Mobile Crisis Teams"]
        if "VNS Health" in matches:
            matches = [org for org in matches if org != "Mobile Crisis Teams"]
        if GENERIC.match(name):
            canonical, method = None, "generic"
        elif len(matches) == 1:
            canonical = matches[0]
            method = "reviewed_alias"
        elif len(matches) > 1:
            canonical, method = name, "ambiguous"
        else:
            canonical, method = name, "exact_label"
        recognized.append({**row, "referral_order": index, "organization": canonical,
                           "organization_key": name_key(canonical) if canonical else None,
                           "match_method": method,
                           "candidate_organizations": matches})
    return recognized


def contact_signals(text, answer_sources):
    body = plain(text)
    # Exclude URLs from phone and address matching.
    body = BARE_URL.sub(" ", body)
    phones = {re.sub(r"\D", "", m.group())[-10:] for m in PHONE.finditer(body)}
    phones.update(SHORT_PHONE.findall(body))
    addresses = {m.group().strip() for m in ADDRESS.finditer(body)}
    intake = set()
    for url, label in answer_sources:
        canonical, host = url_info(url)
        if not host:
            continue
        leaf = unquote(urlsplit(canonical).path.rstrip("/").rsplit("/", 1)[-1])
        url_words = re.sub(r"[-_]", " ", leaf)
        if INTAKE.search(label + " " + url_words):
            intake.add(canonical)
    return {"phone_matches": sorted(phones), "address_matches": sorted(addresses), "intake_links": sorted(intake)}
