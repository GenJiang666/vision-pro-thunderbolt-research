#!/usr/bin/env python3
"""Check published rates, evidence consistency, Markdown links, and X draft lengths."""
import csv
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def x_length(text):
    # Drafts use ASCII. Every URL counts as 23 characters under X's documented rule.
    assert text.isascii(), 'X drafts should stay ASCII for unambiguous length checks'
    return len(re.sub(r'https?://[^\s]+', 'x'*23, text))


def main():
    rows = list(csv.DictReader((ROOT/'data/measurements.csv').open()))
    assert len(rows) == 15
    indexed = {row['id']: row for row in rows}
    for row in rows:
        count, seconds = int(row['bytes']), float(row['seconds'])
        assert count > 0 and seconds > 0
        assert math.isclose(float(row['MB_per_second']), count/seconds/1e6, rel_tol=1e-9, abs_tol=1e-9)
        assert math.isclose(float(row['Gbps']), count/seconds/125000000, rel_tol=1e-9, abs_tol=1e-9)
    events = [json.loads(line) for line in (ROOT/'data/browser-events.redacted.jsonl').read_text().splitlines()]
    browser = next(event for event in events if event['event'] == 'browser_result')
    file_sent = next(event for event in events if event['event'] == 'file_sent')
    assert browser['reported']['bytes'] == int(indexed['stock_browser_128MiB']['bytes'])
    assert math.isclose(browser['reported']['seconds'], float(indexed['stock_browser_128MiB']['seconds']))
    assert file_sent['bytes'] == int(indexed['stock_http_full_file']['bytes'])
    assert math.isclose(file_sent['server_seconds'], float(indexed['stock_http_full_file']['seconds']))
    assert all(event['peer'] == 'VISION_PRO_THUNDERBOLT_IPV4' for event in events if 'peer' in event)
    social = json.loads((ROOT/'social/x-posts.json').read_text())
    for group, posts in social.items():
        for index, post in enumerate(posts):
            count = x_length(post)
            assert count <= 280, (group, index, count)
    broken = []
    for document in [ROOT/'README.md', ROOT/'PUBLISHING.md', *ROOT.glob('docs/*.md'), *ROOT.glob('social/*.md'), ROOT/'lan-file-share/README.md']:
        text = document.read_text()
        for link in re.findall(r'\[[^\]]*\]\(([^)]+)\)', text):
            if link.startswith(('https://', 'http://', '#', 'mailto:')):
                continue
            target = link.split('#', 1)[0]
            if target and not (document.parent/target).exists():
                broken.append((str(document.relative_to(ROOT)), link))
    assert not broken, broken
    print(f'PASS: {len(rows)} rates, original/redacted event consistency, relative links, and all X draft lengths')
    for group, posts in social.items():
        print(group+': '+', '.join(str(x_length(post)) for post in posts))


if __name__ == '__main__':
    main()
