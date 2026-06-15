import re
import string
from typing import List


def _normalize(text: str) -> str:
    return text.lower().translate(str.maketrans("", "", string.punctuation))


def extract_keywords_from_text(text: str) -> list[str]:
    words = _normalize(text).split()
    stopwords = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
        "being", "have", "has", "had", "do", "does", "did", "will", "would",
        "could", "should", "may", "might", "shall", "can", "need", "must",
        "it", "its", "this", "that", "these", "those", "i", "you", "he", "she",
        "we", "they", "me", "him", "her", "us", "them", "my", "your", "his",
        "their", "our", "not", "no", "nor", "so", "if", "as", "just", "about",
        "above", "below", "between", "after", "before", "all", "each", "every",
        "both", "few", "more", "most", "other", "some", "such", "only", "own",
        "same", "than", "too", "very", "also", "any", "into", "over", "then",
        "there", "these", "while", "which", "who", "whom", "what", "when",
        "where", "why", "how",
    }
    return [w for w in words if w not in stopwords and len(w) > 2]


def match_job(
    resume_skills: list[str],
    job_description: str,
    job_title: str = "",
) -> float:
    if not resume_skills:
        return 0.0

    skill_tokens = set(s.lower() for s in resume_skills)

    # Score against description (primary signal)
    desc_score = 0.0
    if job_description:
        desc_tokens = set(_normalize(job_description).split())
        matched = sum(1 for st in skill_tokens if st in desc_tokens)
        desc_score = matched / len(skill_tokens)

    # Score against title (secondary signal, also used as fallback when desc is empty)
    title_score = 0.0
    if job_title:
        title_tokens = set(_normalize(job_title).split())
        if title_tokens:
            title_matched = sum(1 for st in skill_tokens if st in title_tokens)
            title_score = title_matched / len(title_tokens)

    if job_description:
        # Description available: weight it heavily, title as a bonus
        raw = desc_score * 0.75 + title_score * 0.25
    else:
        # No description (e.g. LinkedIn search results without fetched details):
        # fall back entirely to title matching
        raw = title_score

    return max(0.0, min(1.0, raw))
