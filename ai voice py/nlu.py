"""
nlu.py
Very small rule-based natural-language understanding layer.
Good enough for a demo voice agent without needing an external LLM.

If you want much better understanding of messy speech, swap `parse_intent`
to call the Anthropic API (Claude) with the transcript and ask it to return
JSON with {intent, doctor, date, time, patient_name}. The rest of the
agent code doesn't need to change -- it just consumes the returned dict.
"""

import re
from datetime import datetime, timedelta

try:
    import dateparser  # pip install dateparser
    _HAS_DATEPARSER = True
except ImportError:
    _HAS_DATEPARSER = False

INTENT_KEYWORDS = {
    "check_schedule": ["schedule", "doctor's schedule", "doctor schedule", "what does the schedule look like"],
    "list_slots": ["available slot", "available slots", "free slot", "open slot", "what slots", "which slots", "any slots"],
    "book": ["book", "schedule an appointment", "make an appointment", "reserve", "set up an appointment"],
    "cancel": ["cancel", "remove my appointment", "call off"],
    "list_doctors": ["which doctors", "list doctors", "what doctors", "who are the doctors"],
    "help": ["help", "what can you do"],
    "exit": ["exit", "quit", "bye", "goodbye", "stop"],
}


def _match_intent(text: str) -> str:
    t = text.lower()
    for intent, phrases in INTENT_KEYWORDS.items():
        for p in phrases:
            if p in t:
                return intent
    return "unknown"


def extract_date(text: str) -> str:
    """
    Returns 'YYYY-MM-DD' or None. Handles 'today', 'tomorrow', weekday names,
    and generic phrases via dateparser if installed.
    """
    t = text.lower()
    today = datetime.now()

    if "today" in t:
        return today.strftime("%Y-%m-%d")
    if "tomorrow" in t:
        return (today + timedelta(days=1)).strftime("%Y-%m-%d")

    weekdays = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for i, wd in enumerate(weekdays):
        if wd in t:
            days_ahead = (i - today.weekday()) % 7
            days_ahead = days_ahead or 7  # "monday" said on a monday -> next monday
            return (today + timedelta(days=days_ahead)).strftime("%Y-%m-%d")

    # explicit ISO date
    iso = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    if iso:
        return iso.group(1)

    if _HAS_DATEPARSER:
        dt = dateparser.parse(text, settings={"PREFER_DATES_FROM": "future"})
        if dt:
            return dt.strftime("%Y-%m-%d")

    return None


def extract_time(text: str) -> str:
    """Returns 'HH:MM' 24h or None."""
    t = text.lower()

    # 24h like 14:30
    m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", t)
    if m:
        return f"{int(m.group(1)):02d}:{m.group(2)}"

    # 12h like "3 pm", "3:30 pm", "3pm"
    m = re.search(r"\b(1[0-2]|0?[1-9])(?::([0-5]\d))?\s*(am|pm)\b", t)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2)) if m.group(2) else 0
        if m.group(3) == "pm" and hour != 12:
            hour += 12
        if m.group(3) == "am" and hour == 12:
            hour = 0
        return f"{hour:02d}:{minute:02d}"

    return None


def extract_patient_name(text: str) -> str:
    """
    Looks for patterns like 'for John Smith', 'name is John Smith',
    'patient John Smith', 'under the name John Smith'.
    """
    patterns = [
        r"(?:for|name is|patient|under the name|under)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?)",
    ]
    for p in patterns:
        m = re.search(p, text)
        if m:
            return m.group(1).strip()
    return None


def extract_confirmation_number(text: str):
    m = re.search(r"#?\s*(?:number|confirmation|appointment)?\s*#?\s*(\d{1,6})\b", text.lower())
    if m:
        return int(m.group(1))
    return None


def extract_doctor_fragment(text: str) -> str:
    """Grabs whatever follows 'dr' / 'doctor' as a name fragment, or a specialty keyword."""
    m = re.search(r"(?:dr\.?|doctor)\s+([a-zA-Z]+)", text, re.IGNORECASE)
    if m:
        return m.group(1)

    specialties = ["dentist", "pediatrician", "physician", "general", "cardiologist", "dermatologist"]
    t = text.lower()
    for s in specialties:
        if s in t:
            return s
    return None


def parse_intent(text: str) -> dict:
    """
    Main entry point. Returns a dict:
    {
      "intent": one of the INTENT_KEYWORDS keys or "unknown",
      "doctor_fragment": str or None,
      "date": "YYYY-MM-DD" or None,
      "time": "HH:MM" or None,
      "patient_name": str or None,
      "confirmation_number": int or None,
      "raw": original text
    }
    """
    return {
        "intent": _match_intent(text),
        "doctor_fragment": extract_doctor_fragment(text),
        "date": extract_date(text),
        "time": extract_time(text),
        "patient_name": extract_patient_name(text),
        "confirmation_number": extract_confirmation_number(text),
        "raw": text,
    }
