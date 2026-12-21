"""Locate named numeric observations in supplied, point-in-time excerpts.

This is literal matching, not a claim about access, issuer identity, metric scope,
causality, actual future disclosure, or whether a proxy distinguishes hypotheses.
"""
from __future__ import annotations
from datetime import datetime, timezone
import re
from urllib.parse import urlsplit

_METRICS = (
    ('營收', r'淨營收|總營收|合併營收|營業收入|營收|net revenues?|total revenues?|revenues?'),
    ('毛利率', r'毛利率|gross\s+(?:profit\s+)?margins?'),
    ('營業利益', r'營業利益|營業利潤|營益|operating\s+(?:income|profit)'),
    ('訂單', r'淨新增訂單|新增訂單|訂單|net\s+bookings|new\s+orders?'),
    ('交易量', r'交易量|交易筆數|交易額|transaction\s+(?:count|volume)'),
    ('出貨量', r'出貨量|交付量|shipment\s+(?:volume|units)|units\s+(?:shipped|delivered)'),
    ('客戶數', r'客戶數|客戶數量|customers?|users?'),
)
_METRIC_RE = re.compile('|'.join(f'(?P<m{i}>{p})' for i, (_, p) in enumerate(_METRICS)), re.I)
_AMOUNT = re.compile(
    r'(?:US\$|NT\$|HK\$|USD|EUR|TWD|\$|€|£|¥)\s*[+-]?\d[\d,]*(?:\.\d+)?(?:\s*(?:million|billion|trillion))?'
    r'|[+-]?\d[\d,]*(?:\.\d+)?\s*(?:%|百分點|億(?:美元|元)?|萬(?:元|美元|戶|家|台|件)|百萬(?:美元|元|戶|家)|美元|歐元|元|million\b|billion\b|units?\b|customers?\b)', re.I)
_SPLIT = re.compile(r'[。！？；;!?\n]|(?<!\d)\.(?!\d)')
_MISSING = re.compile(r'未(?:披露|揭露|公布|公開)|尚未(?:披露|揭露|公布|公開)|未知|不詳|not\s+disclosed|undisclosed|unknown', re.I)
_OTHER_METRIC = re.compile(r'營收|收入|毛利|淨利|利潤|利益|成本|費用|資產|現金|EPS|revenue|income|margin|cost|profit|assets|cash', re.I)


def _stamp(s):
    try:
        d = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
        return d.astimezone(timezone.utc) if d.tzinfo else None
    except (TypeError, ValueError, OverflowError):
        return None


def _https(s):
    try:
        p = urlsplit(s)
        return p.scheme == 'https' and bool(p.hostname) and not (p.username or p.password)
    except (TypeError, ValueError):
        return False


def collect(evidence, as_of, limit=8):
    """Extract exact, timestamp-qualified snippets, retaining source and evidence ID.

    Documents already visible through the application are further filtered here;
    a missing time, timestamp without timezone, non-excerpt or future observation
    is excluded. An HTTPS address alone is never treated as proof of accessibility.
    """
    cutoff = _stamp(as_of)
    if cutoff is None:
        return []
    result, seen = [], set()
    for e in evidence:
        if e.get('kind') != 'disclosure' or e.get('synthetic') is not False or e.get('text_format') != 'excerpt':
            continue
        pub, got = _stamp(e.get('published_at')), _stamp(e.get('obtained_at'))
        if not pub or not got or max(pub, got) > cutoff or not _https(e.get('source', '')):
            continue
        if not isinstance(e.get('id'), str) or not isinstance(e.get('quote'), str):
            continue
        for clause in _SPLIT.split(e['quote']):
            if _MISSING.search(clause):
                continue
            for m in _METRIC_RE.finditer(clause):
                tail = clause[m.end():m.end()+45]
                # Stop before another metric or listed clause; its value is not
                # a number for this metric. This only finds leads, not facts.
                tail = re.split(r'(?<!\d),|,(?!\d)|[，、]', tail, maxsplit=1)[0]
                other = _OTHER_METRIC.search(tail)
                if other:
                    tail = tail[:other.start()]
                num = _AMOUNT.search(tail)
                if not num:
                    continue
                # Keep original text only: no arithmetic or cross-clause joins.
                lo, hi = max(0, m.start()-70), min(len(clause), m.end()+num.end()+70)
                excerpt = clause[lo:hi].strip()
                key = (e['id'], m.lastgroup, excerpt)
                if key in seen:
                    continue
                seen.add(key)
                index = int(m.lastgroup[1:])
                result.append({'evidence_id': e['id'], 'source': e['source'],
                               'metric_label': _METRICS[index][0], 'excerpt': excerpt,
                               'published_at': e['published_at'], 'obtained_at': e['obtained_at'],
                               'status': 'visible_input_only'})
                if len(result) >= limit:
                    return result
    return result


def related(metric, candidates):
    """Return literal category overlap, never proof the scope or period matches."""
    labels = {_METRICS[int(m.lastgroup[1:])][0] for m in _METRIC_RE.finditer(metric)}
    return [x for x in candidates if x['metric_label'] in labels]
