"""Resolve saved Google grounding redirects without visiting the destination sites."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

from extract import GOOGLE_REDIRECT, provider_text_links, url_info


def is_redirect(url):
    try:
        parts = urlsplit(url)
        return (parts.scheme == "https" and parts.netloc == GOOGLE_REDIRECT
                and parts.path.startswith("/grounding-api-redirect/"))
    except ValueError:
        return False


def resolve(url):
    if not is_redirect(url):
        raise ValueError("Expected a saved Google grounding redirect")
    result = {"raw_url": url, "checked_at": datetime.now(timezone.utc).isoformat(),
              "destination_url": None}
    try:
        # Use curl's system trust store. Without -L it contacts only Google.
        response = subprocess.run(
            ["curl", "-q", "-sS", "--proto", "=https", "--max-time", "8", "-o", "/dev/null",
             "-w", "%{http_code} %{redirect_url}", "--", url],
            capture_output=True, text=True, check=True,
        )
        status, _, location = response.stdout.strip().partition(" ")
        if status in {"301", "302", "303", "307", "308"} and location and url_info(location)[1]:
            result.update(status="resolved", destination_url=location)
        else:
            result["status"] = f"http_{status}"
    except subprocess.CalledProcessError:
        result["status"] = "network_error"
    return result


def read_cache(path):
    if not path.exists():
        return {}
    with path.open() as stream:
        return {entry["raw_url"]: entry for line in stream if line.strip() for entry in [json.loads(line)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("--workers", type=int, choices=range(1, 13), default=8)
    parser.add_argument("--retry-transient", action="store_true")
    args = parser.parse_args()
    urls = set()
    for line in args.snapshot.open():
        _, links = provider_text_links(json.loads(line))
        urls.update(link["raw_url"] for link in links if is_redirect(link["raw_url"]))
    cache = read_cache(args.cache)
    transient = {"network_error", "http_429", "http_500", "http_502", "http_503", "http_504"}
    missing = sorted(u for u in urls if u not in cache or
                     (args.retry_transient and cache[u]["status"] in transient))
    print(f"{len(urls)} distinct redirects; checking {len(missing)}", flush=True)
    args.cache.parent.mkdir(parents=True, exist_ok=True)
    with args.cache.open("a", buffering=1) as output, ThreadPoolExecutor(max_workers=args.workers) as pool:
        for offset in range(0, len(missing), 100):
            for result in pool.map(resolve, missing[offset:offset + 100]):
                output.write(json.dumps(result, ensure_ascii=False) + "\n")
                cache[result["raw_url"]] = result
            print(f"Checked {min(offset + 100, len(missing))}/{len(missing)}", flush=True)


if __name__ == "__main__":
    main()
