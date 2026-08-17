"""
Backs the 'AI Assistant: ticket summaries and suggested fixes' module.

Two providers, selected automatically:

  * local-heuristic (default, no API key needed): an extractive summarizer
    (frequency-weighted sentence scoring) plus a keyword-matched knowledge
    base of common IT fixes. Fully deterministic and free to run, so the
    feature works the moment you clone the repo.

  * anthropic (opt-in): if ANTHROPIC_API_KEY is set, calls the real Claude
    API for a proper generated summary/suggestion instead. This is the
    'production' path the guide's Executive Summary describes
    ('AI-assisted support') — swap providers with one environment
    variable, no code changes.

Either path returns the same (summary, suggested_fix, confidence, provider)
shape so routers/callers never need to know which one ran.
"""
import json
import re
from collections import Counter

from .config import settings

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "have", "has", "are", "was",
    "were", "been", "from", "into", "onto", "will", "would", "could", "should",
    "about", "after", "before", "there", "their", "them", "then", "than",
    "when", "what", "which", "while", "your", "you", "our", "not", "but",
    "can", "cannot", "unable", "issue", "issues", "problem", "please",
}

KNOWLEDGE_BASE: list[tuple[re.Pattern, str]] = [
    (
        re.compile(r"password|locked out|login|log in|2fa|mfa", re.I),
        "Verify the requester's identity, reset the password through the identity "
        "provider, and prompt re-enrollment in MFA if the account uses it.",
    ),
    (
        re.compile(r"\bvpn\b|remote access", re.I),
        "Confirm the VPN client version and certificate expiry, and check the "
        "user's group membership against the current VPN access policy.",
    ),
    (
        re.compile(r"printer|printing|toner|paper jam|spooler", re.I),
        "Restart the print spooler service, confirm the printer's queue and VLAN, "
        "and reinstall the driver if jobs are stuck rather than printing.",
    ),
    (
        re.compile(r"\bslow\b|freeze|freezing|lag|performance", re.I),
        "Check CPU/memory/disk utilization for the device in the Monitoring module, "
        "clear temp files, and confirm no single process is pegging a core.",
    ),
    (
        re.compile(r"disk space|storage full|out of space", re.I),
        "Run disk cleanup and clear temp/cache directories; check for an oversized "
        "log file before provisioning additional storage.",
    ),
    (
        re.compile(r"wi-?fi|wireless|no internet|connectivity", re.I),
        "Identify which access point the device associates with, check for DHCP "
        "lease exhaustion, and test a wired connection to isolate the failure.",
    ),
    (
        re.compile(r"\bemail\b|outlook|inbox|mailbox", re.I),
        "Verify mailbox quota and mail-flow rules for the account, and confirm the "
        "client's server settings match the mail provider's current endpoints.",
    ),
    (
        re.compile(r"software|install|application|update|upgrade", re.I),
        "Confirm the software is on the approved catalogue and there isn't a "
        "pending reboot; deploy through the standard tool rather than manually.",
    ),
]
DEFAULT_FIX = (
    "Reproduce the issue with the requester, capture the exact error text or a "
    "screenshot, and cross-check Monitoring and the Audit Log for related "
    "device or account activity in the same time window."
)


def _split_sentences(text: str) -> list[str]:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return [s.strip() for s in sentences if s.strip()]


def _score_sentences(sentences: list[str], full_text: str) -> list[float]:
    words = re.findall(r"[a-zA-Z]{3,}", full_text.lower())
    freq = Counter(w for w in words if w not in STOPWORDS)
    scores = []
    for sentence in sentences:
        s_words = re.findall(r"[a-zA-Z]{3,}", sentence.lower())
        score = sum(freq.get(w, 0) for w in s_words)
        scores.append(score / (len(s_words) + 1))
    return scores


def heuristic_summarize(title: str, description: str, comment_bodies: list[str]) -> str:
    sentences = _split_sentences(description)
    if len(sentences) <= 2:
        base_summary = description.strip()
    else:
        full_text = " ".join([title, description] + comment_bodies)
        scores = _score_sentences(sentences, full_text)
        top_idx = sorted(range(len(sentences)), key=lambda i: scores[i], reverse=True)[:2]
        top_idx.sort()
        base_summary = " ".join(sentences[i] for i in top_idx)

    if comment_bodies:
        base_summary += f" ({len(comment_bodies)} follow-up comment{'s' if len(comment_bodies) != 1 else ''} on the thread.)"
    return base_summary


def suggest_fix(full_text: str) -> tuple[str, float]:
    for pattern, fix in KNOWLEDGE_BASE:
        if pattern.search(full_text):
            return fix, 0.6
    return DEFAULT_FIX, 0.3


def _summarize_with_anthropic(
    title: str, description: str, comments_text: str
) -> tuple[str, str, float] | None:
    if not settings.ANTHROPIC_API_KEY:
        return None
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        prompt = (
            "You are an IT helpdesk assistant. Given this ticket, respond with ONLY "
            "a JSON object (no markdown fences, no preamble) with keys 'summary' "
            "(one or two sentences) and 'suggested_fix' (one concrete, actionable "
            "next step for the technician).\n\n"
            f"Title: {title}\nDescription: {description}\nComments: {comments_text or 'none'}"
        )
        response = client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )
        text = "".join(block.text for block in response.content if block.type == "text")
        parsed = json.loads(text.strip())
        return parsed["summary"], parsed["suggested_fix"], 0.9
    except Exception:
        # Any failure (bad key, network, malformed JSON) falls back silently
        # to the local heuristic below rather than breaking the request.
        return None


def summarize_ticket(
    title: str, description: str, comment_bodies: list[str]
) -> tuple[str, str, float, str]:
    comments_text = "\n".join(comment_bodies)
    remote = _summarize_with_anthropic(title, description, comments_text)
    if remote:
        summary, fix, confidence = remote
        return summary, fix, confidence, "anthropic"

    summary = heuristic_summarize(title, description, comment_bodies)
    fix, confidence = suggest_fix(f"{title} {description} {comments_text}")
    return summary, fix, confidence, "local-heuristic"
