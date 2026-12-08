#!/usr/bin/env python3
"""Check internal links and optionally probe remote references."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from validate_repository import ROOT, check_links, report, standard_markdown_files


def remote_urls(paths):
    import re

    pattern = re.compile(r"https?://[^\s)>]+")
    return sorted({
        url
        for path in paths
        for url in pattern.findall(path.read_text(encoding="utf-8"))
    })


def probe(url, timeout=8):
    """Return (url, status, issue). An issue starting with "HTTP " is a confirmed failure; any
    other issue means the reference could not be verified."""
    headers = {"User-Agent": "Engineering-Standards-Link-Check/1.0"}
    request = Request(url, method="HEAD", headers=headers)
    try:
        with urlopen(request, timeout=timeout) as response:
            return url, response.status, None
    except HTTPError as error:
        if error.code in {403, 404, 405, 501}:
            fallback = Request(url, headers={**headers, "Range": "bytes=0-0"})
            try:
                with urlopen(fallback, timeout=timeout) as response:
                    return url, response.status, None
            except HTTPError as retry_error:
                if retry_error.code in {401, 403, 429} or retry_error.code >= 500:
                    return url, retry_error.code, "remote server did not permit verification"
                return url, retry_error.code, f"HTTP {retry_error.code}"
            except (URLError, TimeoutError) as retry_error:
                return url, None, f"remote check failed: {retry_error}"
        if error.code in {401, 403, 429} or error.code >= 500:
            return url, error.code, "remote server did not permit verification"
        return url, error.code, f"HTTP {error.code}"
    except (URLError, TimeoutError) as error:
        return url, None, f"remote check failed: {error}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--external", action="store_true",
        help="also make network requests to check remote URLs (access-denied and transient responses are warnings)",
    )
    args = parser.parse_args()
    markdown = standard_markdown_files()
    markdown += [ROOT / name for name in (
        "README.md", "AGENTS.md", "CLAUDE.md", "CODEX.md",
        "CONTRIBUTING.md", "INDEX.md", "PROGRESS.md", "QUALITY_ASSESSMENT.md",
        "REVIEW_TRACKER.md", "CHANGELOG.md", ".github/copilot-instructions.md",
    )]
    internal_errors = check_links(markdown)
    result = report("Internal Markdown link validation", internal_errors)
    if not args.external:
        print("Remote URL checks skipped; pass --external to probe them.")
        return result

    urls = remote_urls(markdown)
    errors = []
    warnings = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(probe, url) for url in urls]
        for future in as_completed(futures):
            url, status, issue = future.result()
            if not issue:
                continue
            line = f"{url}: {issue}"
            if issue.startswith("HTTP "):
                errors.append(line)
            else:
                warnings.append(line)
    print(f"Remote references checked: {len(urls)}")
    for warning in sorted(warnings):
        print(f"WARNING: {warning}")
    for error in sorted(errors):
        print(f"ERROR: {error}")
    print(f"Remote result: {'FAIL' if errors else 'PASS'} ({len(errors)} broken, {len(warnings)} not verified)")
    return 1 if result or errors else 0


if __name__ == "__main__":
    sys.exit(main())
