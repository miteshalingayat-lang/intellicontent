"""Transparent, rule-based SEO analysis.

The score is calculated only from the rules below. It is NOT a Google
ranking, and it does not use any live search-engine data.
"""
import re

WORD_RE = re.compile(r"\b[\w']+\b")


def count_syllables(word):
    word = word.lower()
    count = len(re.findall(r"[aeiouy]+", word))
    if word.endswith("e") and not word.endswith("le") and count > 1:
        count -= 1
    return max(count, 1)


def analyze_seo(text, keyword):
    words = WORD_RE.findall(text)
    word_count = len(words)
    if word_count == 0:
        raise ValueError("The content has no words to analyze.")

    # --- keyword metrics -------------------------------------------------
    kw = keyword.strip().lower()
    pattern = r"(?<!\w)" + re.escape(kw) + r"(?!\w)"
    keyword_count = len(re.findall(pattern, text.lower()))
    kw_len = max(len(kw.split()), 1)
    density = round(keyword_count * kw_len / word_count * 100, 2)
    first_100 = " ".join(words[:100]).lower()
    in_intro = bool(re.search(pattern, first_100))

    # --- structure metrics ----------------------------------------------
    headings = len(re.findall(r"^\s{0,3}#{1,6}\s+\S", text, re.M))
    headings += len(re.findall(r"<h[1-6][\s>]", text, re.I))

    sentences = [s for s in re.split(r"[.!?]+(?:\s|$)", text) if WORD_RE.search(s)]
    sentence_count = max(len(sentences), 1)
    avg_sentence = round(word_count / sentence_count, 1)

    syllables = sum(count_syllables(w) for w in words)
    flesch = 206.835 - 1.015 * (word_count / sentence_count) - 84.6 * (syllables / word_count)
    flesch = round(max(0, min(100, flesch)), 1)
    if flesch >= 70:
        read_label = "Easy to read"
    elif flesch >= 50:
        read_label = "Fairly easy"
    elif flesch >= 30:
        read_label = "Difficult"
    else:
        read_label = "Very difficult"

    # --- scoring (total 100) --------------------------------------------
    if word_count >= 800: p_len = 20
    elif word_count >= 500: p_len = 16
    elif word_count >= 300: p_len = 12
    elif word_count >= 150: p_len = 6
    else: p_len = 2

    if 1.0 <= density <= 2.5: p_den = 25
    elif 0.5 <= density < 1.0 or 2.5 < density <= 3.5: p_den = 15
    elif density > 0: p_den = 8
    else: p_den = 0

    p_intro = 10 if in_intro else 0

    if headings >= 3: p_head = 15
    elif headings == 2: p_head = 10
    elif headings == 1: p_head = 6
    else: p_head = 0

    if 10 <= avg_sentence <= 20: p_sent = 15
    elif 8 <= avg_sentence <= 25: p_sent = 10
    else: p_sent = 4

    if flesch >= 60: p_read = 15
    elif flesch >= 50: p_read = 10
    elif flesch >= 30: p_read = 6
    else: p_read = 2

    score = p_len + p_den + p_intro + p_head + p_sent + p_read
    if score >= 80: category = "Excellent"
    elif score >= 60: category = "Good"
    elif score >= 40: category = "Needs Improvement"
    else: category = "Poor"

    # --- suggestions -----------------------------------------------------
    tips = []
    if word_count < 300:
        tips.append(f"Your content has {word_count} words. Aim for at least 300 (600+ for articles).")
    if keyword_count == 0:
        tips.append(f'The keyword "{keyword}" does not appear in the content. Add it naturally.')
    elif density < 1.0:
        tips.append(f"Keyword density is {density}%. Use the keyword a few more times (ideal: 1-2.5%).")
    elif density > 2.5:
        tips.append(f"Keyword density is {density}%, which may look like keyword stuffing. Reduce repetition.")
    if keyword_count and not in_intro:
        tips.append("Mention the keyword within the first 100 words.")
    if headings < 3:
        tips.append("Add more headings (H1/H2/H3, or lines starting with #) to structure the content.")
    if avg_sentence > 20:
        tips.append(f"Average sentence length is {avg_sentence} words. Shorten long sentences.")
    elif avg_sentence < 8:
        tips.append(f"Average sentence length is only {avg_sentence} words. Combine some short sentences.")
    if flesch < 50:
        tips.append("Readability is low. Use simpler words and shorter sentences.")
    if not tips:
        tips.append("Great job! Your content meets all of the basic checks.")

    return {
        "score": score,
        "category": category,
        "word_count": word_count,
        "keyword_count": keyword_count,
        "keyword_density": density,
        "heading_count": headings,
        "avg_sentence_length": avg_sentence,
        "readability_score": flesch,
        "readability_label": read_label,
        "breakdown": [
            {"label": "Content length", "points": p_len, "max": 20},
            {"label": "Keyword density", "points": p_den, "max": 25},
            {"label": "Keyword in introduction", "points": p_intro, "max": 10},
            {"label": "Headings", "points": p_head, "max": 15},
            {"label": "Sentence length", "points": p_sent, "max": 15},
            {"label": "Readability", "points": p_read, "max": 15},
        ],
        "suggestions": tips,
        "disclaimer": "This score comes from simple on-page rules. It is not a Google ranking or live search-engine score.",
    }
