# Clinic Voice Agent (Python)

A voice agent for a doctor's clinic that can:
- Tell the caller which doctors are available
- Check a doctor's schedule for a given date
- Tell the caller which appointment slots are open
- Book an appointment
- Cancel an appointment (by confirmation number or patient name)

Works in two modes:
1. **Voice mode** (default) — listens through your microphone and speaks replies aloud.
2. **Text mode** (`python agent.py --text`, or automatic fallback) — type instead of speak,
   useful for servers, testing, or if you don't have mic/speaker libraries installed.

## Project layout

```
voice_clinic_agent/
├── db.py              # SQLite storage: doctors, appointments
├── scheduler.py        # Business logic: slot generation, booking, cancelling
├── nlu.py              # Rule-based intent + entity extraction from text
├── voice_interface.py  # Speech-to-text / text-to-speech wrapper (+ text fallback)
├── agent.py            # Main dialogue loop -- run this
├── requirements.txt
└── README.md
```

## Setup

```bash
# 1. (Recommended) create a virtual environment
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt
```

Voice mode needs `pyaudio`, which needs PortAudio installed at the OS level first:
- **Linux:** `sudo apt-get install portaudio19-dev` then `pip install pyaudio`
- **Mac:** `brew install portaudio` then `pip install pyaudio`
- **Windows:** `pip install pipwin && pipwin install pyaudio`

If you skip all of this, the agent still runs fine — it just falls back to
typing instead of talking.

## Run it

```bash
python agent.py            # voice mode (falls back to text automatically if mic/TTS unavailable)
python agent.py --text     # force text-only mode
```

## Example things to say / type

- "What doctors do you have?"
- "Check Dr. Sharma's schedule for tomorrow"
- "What slots are available with the dentist on Friday?"
- "Book an appointment with Dr. Mehta tomorrow at 3pm for John Smith"
- "Cancel appointment number 4"
- "Cancel my appointment, my name is John Smith"

## Demo data

On first run, `clinic.db` (SQLite) is created and seeded with 3 demo doctors:

| Doctor | Specialty | Hours | Slot length | Off days |
|---|---|---|---|---|
| Dr. Anita Sharma | General Physician | 09:00–13:00 | 20 min | Sunday |
| Dr. Rohan Mehta | Dentist | 11:00–17:00 | 30 min | Sunday |
| Dr. Kavita Rao | Pediatrician | 10:00–14:00 | 15 min | Sunday, Wednesday |

Edit the `demo_doctors` list in `db.py` to add your real doctors, or write
your own script against `db.py`'s functions (it's just SQLite).

## How it works

1. `voice_interface.py` turns speech into text (Google Web Speech API via
   `SpeechRecognition`) and text into speech (`pyttsx3`, fully offline).
2. `nlu.py` looks at the transcript with keyword matching + regex to figure out
   the **intent** (check schedule / list slots / book / cancel / etc.) and pull out
   **entities** (doctor name, date, time, patient name, confirmation number).
3. `agent.py` runs the conversation loop: it calls the right `scheduler.py`
   function for the intent, asks a follow-up question if something's missing
   (e.g. "Who is this appointment for?"), and speaks the result.
4. `scheduler.py` + `db.py` handle the actual scheduling rules (working hours,
   slot size, days off, conflict checking) against a small SQLite database.

## Improving the understanding (optional)

The built-in NLU (`nlu.py`) is deliberately simple rule-based matching so the
whole project runs with no external API calls. If you want it to understand
much messier speech, replace `nlu.parse_intent()` with a call to the Claude
API: send it the transcript and ask for a JSON object with
`{intent, doctor, date, time, patient_name}`, then feed that straight into
the same `agent.py` handlers — no other code needs to change.

## Notes

- Speech recognition here uses Google's free Web Speech API through the
  `SpeechRecognition` library, which requires an internet connection when
  running in voice mode. Text mode needs no internet at all.
- For a phone-based (not laptop-mic) voice agent, you'd swap `voice_interface.py`
  for a telephony integration (e.g. Twilio Voice + streaming STT) — `agent.py`,
  `nlu.py`, `scheduler.py`, and `db.py` would stay exactly the same.
