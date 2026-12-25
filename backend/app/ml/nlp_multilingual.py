"""Multilingual Python NLP utilities for English (en), Hindi (hi), and Gujarati (gu).

Uses NLTK tokenization when corpora are available, with safe offline Unicode-aware
fallbacks for Devanagari (Hindi) and Gujarati scripts plus Hinglish / Roman Gujarati.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Tuple

import nltk

from app.ml.constants import EMOTION_CLASSES, EMOTION_EMOJIS, SUPPORTED_LANGUAGES

# Unicode blocks
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_GUJARATI_RE = re.compile(r"[\u0A80-\u0AFF]")
_UNICODE_WORD_RE = re.compile(r"[\w\u0900-\u097F\u0A80-\u0AFF']+", re.UNICODE)
_SENT_SPLIT_RE = re.compile(r"[.!?।\u0964]+")

# Offline stopwords for English, Hindi (Devanagari + Hinglish), Gujarati (Script + Roman)
_STOPWORDS: Dict[str, set[str]] = {
    "en": {
        "a", "an", "the", "is", "are", "was", "were", "am", "be", "been", "being",
        "to", "of", "in", "on", "at", "for", "with", "about", "by", "from", "as",
        "into", "that", "this", "these", "those", "i", "me", "my", "you", "your",
        "he", "she", "it", "we", "they", "and", "or", "but", "if", "so", "very",
        "just", "do", "does", "did", "have", "has", "had", "will", "would", "can",
    },
    "hi": {
        "है", "हैं", "था", "थी", "थे", "का", "की", "के", "में", "पर", "से", "को",
        "और", "या", "यह", "वह", "मैं", "मेरा", "मेरी", "तुम", "आप", "हम", "बहुत",
        "एक", "भी", "तो", "ही", "ने", "कर", "रहा", "रही", "रहे", "हो", "गया",
        "hai", "hain", "tha", "thi", "ka", "ki", "ke", "mein", "me", "se", "ko",
        "aur", "ya", "ye", "woh", "main", "mai", "mera", "tum", "aap", "hum", "bahut",
        "ek", "bhi", "to", "hi", "kar", "raha", "rahi", "ho", "gaya",
    },
    "gu": {
        "છે", "છું", "હતો", "હતી", "હતું", "ના", "ની", "નું", "નો", "માં", "પર",
        "થી", "ને", "અને", "અથવા", "આ", "તે", "હું", "મારું", "તમે", "આપણે", "ખૂબ",
        "એક", "પણ", "તો", "જ", "કરી", "રહ્યો", "રહી", "થયું", "ગયું", "હોય",
        "che", "chhe", "chhu", "hato", "hati", "na", "ni", "nu", "no", "ma", "thi",
        "ane", "aa", "te", "hu", "maru", "tame", "aapne", "khub", "ek", "pan", "to",
    },
}

# Romanized hints for language detection
_HINDI_HINTS = {"khush", "khushi", "dukhi", "gussa", "dar", "acha", "bahut", "yaar", "nahi", "kya", "mera", "mujhe", "hairaan", "darr"}
_GUJARATI_HINTS = {"khush", "majama", "maja", "dukhi", "gusso", "bheet", "bik", "aashcharya", "chokki", "che", "chhe", "hu", "khub", "sarash", "saru", "nathi", "shu", "mane", "tame"}

# Multilingual emotion cue lexicons (Devanagari, Gujarati, Romanized + English)
MULTILINGUAL_EMOTION_LEXICON: Dict[str, Dict[str, str]] = {
    "en": {
        # Happy
        "happy": "Happy", "joy": "Happy", "joyful": "Happy", "excited": "Happy", "great": "Happy",
        "awesome": "Happy", "wonderful": "Happy", "fantastic": "Happy", "amazing": "Happy", "love": "Happy",
        "glad": "Happy", "delighted": "Happy", "thrilled": "Happy", "cheerful": "Happy", "proud": "Happy",
        "grateful": "Happy", "thankful": "Happy", "smile": "Happy", "laugh": "Happy", "yay": "Happy",
        "good": "Happy", "best": "Happy", "cute": "Happy", "nice": "Happy", "fun": "Happy",
        "brilliant": "Happy", "excellent": "Happy", "super": "Happy", "blessed": "Happy", "celebrate": "Happy",
        # Sad
        "sad": "Sad", "unhappy": "Sad", "depressed": "Sad", "lonely": "Sad", "cry": "Sad",
        "crying": "Sad", "tears": "Sad", "heartbroken": "Sad", "miss": "Sad", "missed": "Sad",
        "sorry": "Sad", "regret": "Sad", "disappointed": "Sad", "miserable": "Sad", "hopeless": "Sad",
        "lost": "Sad", "hurt": "Sad", "pain": "Sad", "devastated": "Sad", "bad": "Sad", "tired": "Sad",
        # Angry
        "angry": "Angry", "furious": "Angry", "mad": "Angry", "hate": "Angry", "frustrated": "Angry",
        "annoyed": "Angry", "outraged": "Angry", "rage": "Angry", "terrible": "Angry", "horrible": "Angry",
        "worst": "Angry", "unfair": "Angry", "stupid": "Angry", "ridiculous": "Angry", "shut": "Angry",
        "annoying": "Angry", "irritated": "Angry", "fight": "Angry", "scream": "Angry", "unacceptable": "Angry",
        # Fear
        "afraid": "Fear", "scared": "Fear", "fear": "Fear", "terrified": "Fear", "nervous": "Fear",
        "anxious": "Fear", "worried": "Fear", "panic": "Fear", "danger": "Fear", "threat": "Fear",
        "dread": "Fear", "frightened": "Fear", "unsafe": "Fear", "horror": "Fear", "scary": "Fear",
        # Surprise
        "surprised": "Surprise", "surprise": "Surprise", "shocked": "Surprise", "shock": "Surprise",
        "unexpected": "Surprise", "unbelievable": "Surprise", "wow": "Surprise", "whoa": "Surprise",
        "astonished": "Surprise", "amazed": "Surprise", "suddenly": "Surprise", "omg": "Surprise",
        "incredible": "Surprise", "stunned": "Surprise", "really": "Surprise",
        # Neutral (only genuine calm/balanced cues, never temporal words like "today")
        "okay": "Neutral", "normal": "Neutral", "fine": "Neutral", "calm": "Neutral",
    },
    "hi": {
        # Happy (Devanagari + Hinglish)
        "खुश": "Happy", "खुशी": "Happy", "आनंद": "Happy", "प्रसन्न": "Happy", "मज़ा": "Happy",
        "मजा": "Happy", "बढ़िया": "Happy", "अच्छा": "Happy", "शानदार": "Happy", "प्यार": "Happy",
        "धन्यवाद": "Happy", "बधाई": "Happy", "हँसी": "Happy", "मुस्कान": "Happy", "गर्व": "Happy",
        "उत्साहित": "Happy", "सुंदर": "Happy", "अद्भुत": "Happy", "बेहतरीन": "Happy", "पसंद": "Happy",
        "khush": "Happy", "khushi": "Happy", "anand": "Happy", "maja": "Happy", "maza": "Happy",
        "badhiya": "Happy", "acha": "Happy", "accha": "Happy", "shandar": "Happy", "pyaar": "Happy",
        "pyar": "Happy", "dhanyawad": "Happy", "badhai": "Happy", "behtareen": "Happy", "mast": "Happy",
        # Sad
        "दुखी": "Sad", "दुख": "Sad", "उदास": "Sad", "रो": "Sad", "रोना": "Sad", "आँसू": "Sad",
        "अकेला": "Sad", "दर्द": "Sad", "निराश": "Sad", "माफ़": "Sad", "बुरा": "Sad", "टूट": "Sad",
        "अफसोस": "Sad", "थकान": "Sad", "याद": "Sad", "परेशान": "Sad",
        "dukhi": "Sad", "dukh": "Sad", "udas": "Sad", "rona": "Sad", "aansu": "Sad", "akela": "Sad",
        "dard": "Sad", "nirash": "Sad", "afsos": "Sad", "bura": "Sad", "yaad": "Sad", "pareshan": "Sad",
        # Angry
        "गुस्सा": "Angry", "क्रोध": "Angry", "नाराज़": "Angry", "नाराज": "Angry", "नफरत": "Angry",
        "चिढ़": "Angry", "बेकार": "Angry", "बकवास": "Angry", "झगड़ा": "Angry", "गलत": "Angry",
        "घृणा": "Angry", "चुप": "Angry", "बदतमीज़": "Angry", "पागल": "Angry",
        "gussa": "Angry", "naraz": "Angry", "nafrat": "Angry", "bakwas": "Angry", "bekar": "Angry",
        "ghussa": "Angry", "chup": "Angry", "galat": "Angry", "jhagda": "Angry",
        # Fear
        "डर": "Fear", "डरा": "Fear", "भय": "Fear", "खतरा": "Fear", "घबराहट": "Fear",
        "चिंता": "Fear", "घबरा": "Fear", "खौफ": "Fear", "डरावना": "Fear", "असुरक्षित": "Fear",
        "dar": "Fear", "darr": "Fear", "dara": "Fear", "bhay": "Fear", "khatra": "Fear",
        "ghabrahat": "Fear", "chinta": "Fear", "darawna": "Fear", "tension": "Fear",
        # Surprise
        "हैरान": "Surprise", "आश्चर्य": "Surprise", "चौंक": "Surprise", "अरे": "Surprise", "वाह": "Surprise",
        "ओह": "Surprise", "अचानक": "Surprise", "अविश्वसनीय": "Surprise", "कमाल": "Surprise", "सचमुच": "Surprise",
        "hairan": "Surprise", "hairaan": "Surprise", "chauk": "Surprise", "aashcharya": "Surprise",
        "wah": "Surprise", "are": "Surprise", "achanak": "Surprise", "kamaal": "Surprise", "omg": "Surprise",
        # Neutral
        "ठीक": "Neutral", "सामान्य": "Neutral", "शांत": "Neutral",
        "theek": "Neutral", "thik": "Neutral", "normal": "Neutral", "shant": "Neutral",
    },
    "gu": {
        # Happy (Gujarati Script + Roman Gujarati)
        "ખુશ": "Happy", "ખુશી": "Happy", "આનંદ": "Happy", "મજા": "Happy", "સરસ": "Happy",
        "સારું": "Happy", "સારો": "Happy", "અદ્ભુત": "Happy", "પ્રેમ": "Happy", "વહાલ": "Happy",
        "આભાર": "Happy", "અભિનંદન": "Happy", "હસવું": "Happy", "સુંદર": "Happy", "ગર્વ": "Happy",
        "ઉત્સાહ": "Happy", "મસ્ત": "Happy", "ઉત્તમ": "Happy", "ગમે": "Happy", "ગમ્યું": "Happy",
        "khush": "Happy", "khushi": "Happy", "anand": "Happy", "maja": "Happy", "majama": "Happy",
        "saras": "Happy", "saru": "Happy", "sarash": "Happy", "prem": "Happy", "aabhar": "Happy",
        "abhinandan": "Happy", "sundar": "Happy", "mast": "Happy", "gamyu": "Happy", "vahal": "Happy",
        # Sad
        "દુઃખી": "Sad", "દુખી": "Sad", "દુઃખ": "Sad", "દુખ": "Sad", "ઉદાસ": "Sad",
        "રડવું": "Sad", "રડે": "Sad", "આંસુ": "Sad", "એકલું": "Sad", "દર્દ": "Sad",
        "નિરાશ": "Sad", "ખરાબ": "Sad", "યાદ": "Sad", "માફ": "Sad", "અફસોસ": "Sad", "થાક": "Sad",
        "dukhi": "Sad", "dukh": "Sad", "udas": "Sad", "radvu": "Sad", "aansu": "Sad",
        "eklu": "Sad", "dard": "Sad", "nirash": "Sad", "kharab": "Sad", "afsos": "Sad",
        # Angry
        "ગુસ્સો": "Angry", "ગુસ્સે": "Angry", "ક્રોધ": "Angry", "નારાજ": "Angry", "નફરત": "Angry",
        "બકવાસ": "Angry", "નકામું": "Angry", "ઝઘડો": "Angry", "ખોટું": "Angry", "ચીડ": "Angry",
        "gusso": "Angry", "gusse": "Angry", "naraj": "Angry", "nafrat": "Angry", "bakwas": "Angry",
        "nakamu": "Angry", "khotu": "Angry", "jhagdo": "Angry", "chid": "Angry",
        # Fear
        "ડર": "Fear", "બીક": "Fear", "ભય": "Fear", "ગભરામણ": "Fear", "ચિંતા": "Fear",
        "જોખમ": "Fear", "ડરામણું": "Fear", "બીવું": "Fear", "ઘભરા": "Fear",
        "dar": "Fear", "bik": "Fear", "bheet": "Fear", "bhay": "Fear", "gabharaman": "Fear",
        "chinta": "Fear", "jokham": "Fear", "daramnu": "Fear", "bivu": "Fear",
        # Surprise
        "આશ્ચર્ય": "Surprise", "નવાઈ": "Surprise", "ચોંકી": "Surprise", "અરે": "Surprise", "વાહ": "Surprise",
        "ઓહ": "Surprise", "અચાનક": "Surprise", "અવિશ્વસનીય": "Surprise", "કમાલ": "Surprise", "ખરેખર": "Surprise",
        "aashcharya": "Surprise", "navai": "Surprise", "choki": "Surprise", "chokki": "Surprise",
        "are": "Surprise", "wah": "Surprise", "achanak": "Surprise", "kamaal": "Surprise", "kharekhar": "Surprise",
        # Neutral
        "ઠીક": "Neutral", "સામાન્ય": "Neutral", "શાંત": "Neutral",
        "thik": "Neutral", "theek": "Neutral", "shant": "Neutral",
    },
}

# Emoji cues directly inside text
_EMOJI_EMOTION_MAP: Dict[str, str] = {
    "😊": "Happy", "😄": "Happy", "😁": "Happy", "🥰": "Happy", "😍": "Happy", "❤️": "Happy", "🎉": "Happy", "🥳": "Happy", "😂": "Happy", "👍": "Happy",
    "😢": "Sad", "😭": "Sad", "😔": "Sad", "😞": "Sad", "💔": "Sad", "🥺": "Sad", "😥": "Sad",
    "😠": "Angry", "😡": "Angry", "🤬": "Angry", "😤": "Angry", "👿": "Angry",
    "😨": "Fear", "😰": "Fear", "😱": "Fear", "😟": "Fear", "😬": "Fear",
    "😲": "Surprise", "😮": "Surprise", "🤯": "Surprise", "😳": "Surprise", "😯": "Surprise",
    "😐": "Neutral", "😑": "Neutral", "🙂": "Neutral",
}


def detect_language(text: str, preferred: str | None = None) -> str:
    """Detect whether text is English (en), Hindi (hi), or Gujarati (gu)."""
    if preferred and preferred.lower() in {"en", "hi", "gu"}:
        return preferred.lower()
    if not text:
        return "en"

    gu_count = len(_GUJARATI_RE.findall(text))
    hi_count = len(_DEVANAGARI_RE.findall(text))
    if gu_count >= max(1, hi_count):
        return "gu"
    if hi_count > 0:
        return "hi"

    tokens = {t.lower() for t in _UNICODE_WORD_RE.findall(text)}
    gu_hits = len(tokens & _GUJARATI_HINTS)
    hi_hits = len(tokens & _HINDI_HINTS)
    if gu_hits > hi_hits and gu_hits >= 1:
        return "gu"
    if hi_hits >= 1:
        return "hi"
    return "en"


def tokenize_multilingual(text: str, language: str = "en") -> Tuple[List[str], List[str]]:
    """Tokenize using NLTK when English punkt data is present, else Unicode-safe Python tokenizer."""
    cleaned = (text or "").strip()
    if not cleaned:
        return [], []

    tokens: List[str]
    if language == "en":
        try:
            tokens = [t for t in nltk.word_tokenize(cleaned) if _UNICODE_WORD_RE.match(t)]
        except LookupError:
            tokens = _UNICODE_WORD_RE.findall(cleaned)
    else:
        tokens = _UNICODE_WORD_RE.findall(cleaned)

    stop = _STOPWORDS.get(language, _STOPWORDS["en"])
    filtered = [t for t in tokens if t.lower() not in stop and len(t) > 1]
    return tokens, filtered


def extract_multilingual_keywords(text: str, language: str = "en") -> List[Dict[str, Any]]:
    """Return emotion cue keywords & emojis matched in the text."""
    lex = MULTILINGUAL_EMOTION_LEXICON.get(language, MULTILINGUAL_EMOTION_LEXICON["en"])
    tokens, _ = tokenize_multilingual(text, language)
    counts: Dict[str, Tuple[str, int]] = {}

    for tok in tokens:
        key = tok.lower()
        emo = lex.get(key)
        if emo:
            prev_emo, prev_c = counts.get(tok, (emo, 0))
            counts[tok] = (prev_emo, prev_c + 1)

    for ch in text:
        emo = _EMOJI_EMOTION_MAP.get(ch)
        if emo:
            prev_emo, prev_c = counts.get(ch, (emo, 0))
            counts[ch] = (prev_emo, prev_c + 1)

    ranked = sorted(counts.items(), key=lambda kv: (-kv[1][1], kv[0]))[:12]
    return [
        {
            "word": word,
            "emotion": emo,
            "emoji": EMOTION_EMOJIS.get(emo, "😐"),
            "count": count,
            "source": f"{language}_lexicon",
        }
        for word, (emo, count) in ranked
    ]


def predict_emotion_indic_lexicon(text: str, language: str) -> Dict[str, Any]:
    """Deterministic Python NLP lexicon classifier for Hindi/Gujarati when no Indic transformer is loaded."""
    scores: Dict[str, float] = {e: 0.06 for e in EMOTION_CLASSES}
    keywords = extract_multilingual_keywords(text, language)
    has_non_neutral = any(kw["emotion"] != "Neutral" for kw in keywords)
    scores["Neutral"] = 0.10 if has_non_neutral else 0.45

    for kw in keywords:
        emo = kw["emotion"]
        if emo in scores:
            scores[emo] += 1.2 * kw["count"]

    if "!" in text:
        scores["Surprise"] += 0.22
        scores["Happy"] += 0.12
        scores["Angry"] += 0.12
    if "?" in text:
        scores["Surprise"] += 0.12

    total = sum(scores.values())
    probs = {e: round(scores[e] / total, 5) for e in EMOTION_CLASSES}
    predicted = max(probs, key=probs.get)
    lang_meta = SUPPORTED_LANGUAGES.get(language, SUPPORTED_LANGUAGES["en"])

    return {
        "predicted_emotion": predicted,
        "emoji": EMOTION_EMOJIS.get(predicted, "😐"),
        "confidence": round(float(probs[predicted]), 4),
        "probabilities": probs,
        "keywords": keywords,
        "model_name": f"VoxSense Python NLP ({lang_meta['name']} Lexicon)",
        "model_version": f"indic-nlp-{language}-v1",
        "method": "multilingual_lexicon_nlp",
        "note": (
            f"Analyzed {lang_meta['name']} text using Python Unicode NLP + curated {lang_meta['name']} "
            "emotion lexicon (including Romanized spelling). For voice uploads, Whisper also translates "
            f"{lang_meta['name']} speech to English so the DistilRoBERTa transformer can score it!"
        ),
    }


def build_nlp_summary(text: str, language: str) -> Dict[str, Any]:
    """Compute clean, beginner-friendly NLP stats & tokens for any language."""
    tokens, filtered = tokenize_multilingual(text, language)
    sentences = [s.strip() for s in _SENT_SPLIT_RE.split(text.strip()) if s.strip()] or ([text.strip()] if text.strip() else [])
    unique = len({t.lower() for t in tokens})
    return {
        "character_count": len(text.strip()),
        "word_count": len(tokens),
        "unique_words": unique,
        "sentence_count": len(sentences),
        "lexical_diversity": round(unique / max(1, len(tokens)), 3),
        "avg_word_length": round(sum(len(t) for t in tokens) / max(1, len(tokens)), 2),
        "avg_sentence_length": round(len(tokens) / max(1, len(sentences)), 2),
        "exclamation_count": text.count("!"),
        "question_count": text.count("?"),
        "uppercase_word_count": sum(1 for t in tokens if len(t) > 1 and t.isupper()),
        "tokens": tokens[:40],
        "keywords": filtered[:20],
        "language": language,
    }
