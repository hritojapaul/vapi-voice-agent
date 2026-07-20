"""
agent.py
The clinic voice agent. Run this file to start talking to it
(by voice if speech_recognition/pyttsx3/pyaudio are installed and a
mic is available, otherwise by typing).

Supported things it can do:
  - "What doctors do you have?"
  - "Check Dr. Sharma's schedule for tomorrow"
  - "What slots are available with the dentist on Friday?"
  - "Book an appointment with Dr. Mehta tomorrow at 3pm for John Smith"
  - "Cancel appointment number 4"
  - "Cancel my appointment, my name is John Smith"
"""

import sys
import db
import scheduler
import nlu
from voice_interface import VoiceInterface


class ClinicAgent:
    def __init__(self, use_voice: bool = True):
        db.init_db()
        self.voice = VoiceInterface(use_voice=use_voice)
        # simple per-conversation memory to avoid re-asking things
        self.context = {"doctor_id": None, "date": None, "patient_name": None}

    # ---------- helpers ----------

    def resolve_doctor(self, fragment: str):
        """Returns a single doctor dict, or None + speaks clarification if ambiguous/not found."""
        if not fragment:
            return None
        matches = db.find_doctor_by_name(fragment)
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            names = ", ".join(m["name"] for m in matches)
            self.voice.speak(f"I found more than one match: {names}. Could you be more specific?")
            return None
        self.voice.speak(f"I couldn't find a doctor matching '{fragment}'.")
        return None

    def list_doctors(self):
        docs = db.list_doctors()
        lines = [f"{d['name']} ({d['specialty']})" for d in docs]
        self.voice.speak("Here are our doctors: " + "; ".join(lines))

    def handle_check_schedule(self, parsed):
        doctor = self.resolve_doctor(parsed["doctor_fragment"])
        if not doctor:
            return
        date_str = parsed["date"]
        if not date_str:
            self.voice.speak("What date would you like me to check?")
            date_str = nlu.extract_date(self.voice.listen())
        if not date_str:
            self.voice.speak("Sorry, I couldn't understand that date.")
            return
        self.voice.speak(scheduler.describe_schedule(doctor["id"], date_str))

    def handle_list_slots(self, parsed):
        doctor = self.resolve_doctor(parsed["doctor_fragment"])
        if not doctor:
            return
        date_str = parsed["date"]
        if not date_str:
            self.voice.speak("Which date should I check for open slots?")
            date_str = nlu.extract_date(self.voice.listen())
        if not date_str:
            self.voice.speak("Sorry, I couldn't understand that date.")
            return

        available, reason = scheduler.get_available_slots(doctor["id"], date_str)
        if available:
            self.voice.speak(
                f"On {date_str}, {doctor['name']} has these slots open: {', '.join(available)}."
            )
            self.context.update({"doctor_id": doctor["id"], "date": date_str})
        else:
            self.voice.speak(reason)

    def handle_book(self, parsed):
        doctor = self.resolve_doctor(parsed["doctor_fragment"]) or (
            db.get_doctor(self.context["doctor_id"]) if self.context["doctor_id"] else None
        )
        if not doctor:
            self.voice.speak("Which doctor would you like to book with?")
            doctor = self.resolve_doctor(nlu.extract_doctor_fragment(self.voice.listen()))
        if not doctor:
            return

        date_str = parsed["date"] or self.context.get("date")
        if not date_str:
            self.voice.speak("What date would you like?")
            date_str = nlu.extract_date(self.voice.listen())
        if not date_str:
            self.voice.speak("Sorry, I couldn't understand that date.")
            return

        time_str = parsed["time"]
        if not time_str:
            available, reason = scheduler.get_available_slots(doctor["id"], date_str)
            if not available:
                self.voice.speak(reason)
                return
            self.voice.speak(f"Available slots are: {', '.join(available)}. Which time works?")
            time_str = nlu.extract_time(self.voice.listen())
        if not time_str:
            self.voice.speak("Sorry, I couldn't understand that time.")
            return

        patient_name = parsed["patient_name"] or self.context.get("patient_name")
        if not patient_name:
            self.voice.speak("Who is this appointment for? Please tell me the patient's name.")
            patient_name = self.voice.listen().strip()
        if not patient_name:
            self.voice.speak("I need a patient name to book the appointment.")
            return

        success, message, appt_id = scheduler.book_appointment(doctor["id"], patient_name, date_str, time_str)
        self.voice.speak(message)
        if success:
            self.context.update({"doctor_id": doctor["id"], "date": date_str, "patient_name": patient_name})

    def handle_cancel(self, parsed):
        if parsed["confirmation_number"]:
            success, message = scheduler.cancel_appointment(appointment_id=parsed["confirmation_number"])
            self.voice.speak(message)
            return

        patient_name = parsed["patient_name"] or self.context.get("patient_name")
        if not patient_name:
            self.voice.speak("What's the patient's name on the appointment?")
            patient_name = self.voice.listen().strip()
        if not patient_name:
            self.voice.speak("I need either a confirmation number or a patient name to cancel.")
            return

        success, message = scheduler.cancel_appointment(patient_name=patient_name, date_str=parsed["date"])
        self.voice.speak(message)

    def handle_help(self):
        self.voice.speak(
            "I can tell you which doctors we have, check a doctor's schedule, "
            "tell you which slots are free, book an appointment, or cancel one. "
            "Just tell me what you need."
        )

    # ---------- main loop ----------

    def run(self):
        self.voice.speak("Hi, welcome to the clinic. I can check schedules, book, or cancel appointments. How can I help?")
        while True:
            text = self.voice.listen()
            if not text:
                continue

            parsed = nlu.parse_intent(text)
            intent = parsed["intent"]

            if intent == "exit":
                self.voice.speak("Thanks for calling. Goodbye!")
                break
            elif intent == "list_doctors":
                self.list_doctors()
            elif intent == "check_schedule":
                self.handle_check_schedule(parsed)
            elif intent == "list_slots":
                self.handle_list_slots(parsed)
            elif intent == "book":
                self.handle_book(parsed)
            elif intent == "cancel":
                self.handle_cancel(parsed)
            elif intent == "help":
                self.handle_help()
            else:
                self.voice.speak(
                    "I'm not sure I understood. You can ask me to check a schedule, "
                    "list available slots, book an appointment, or cancel one. Say 'help' for options."
                )


if __name__ == "__main__":
    use_voice = "--text" not in sys.argv
    agent = ClinicAgent(use_voice=use_voice)
    agent.run()
