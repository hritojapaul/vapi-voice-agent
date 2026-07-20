"""
voice_interface.py
Wraps speech-to-text (SpeechRecognition + microphone) and text-to-speech (pyttsx3).
Falls back to keyboard/console I/O automatically if the voice libraries or
hardware (mic/speakers) aren't available -- so the same agent code runs
on a laptop with a mic OR in a plain terminal / server.
"""

import sys

VOICE_MODE_AVAILABLE = True
_import_error = None

try:
    import speech_recognition as sr
    import pyttsx3
except ImportError as e:
    VOICE_MODE_AVAILABLE = False
    _import_error = e


class VoiceInterface:
    def __init__(self, use_voice: bool = True, voice_rate: int = 175):
        self.use_voice = use_voice and VOICE_MODE_AVAILABLE
        self.tts_engine = None
        self.recognizer = None
        self.microphone = None

        if self.use_voice:
            try:
                self.recognizer = sr.Recognizer()
                self.microphone = sr.Microphone()
                self.tts_engine = pyttsx3.init()
                self.tts_engine.setProperty("rate", voice_rate)
                with self.microphone as source:
                    self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
            except Exception as e:
                print(f"[voice] Could not initialize microphone/speakers ({e}). Falling back to text mode.")
                self.use_voice = False

        if not self.use_voice and _import_error:
            print(f"[voice] speech_recognition/pyttsx3 not installed ({_import_error}). Using text mode.")
            print("[voice] Install with: pip install SpeechRecognition pyttsx3 pyaudio")

    def speak(self, text: str):
        print(f"Agent: {text}")
        if self.use_voice:
            try:
                self.tts_engine.say(text)
                self.tts_engine.runAndWait()
            except Exception as e:
                print(f"[voice] TTS failed ({e}), continuing in text mode.")

    def listen(self, prompt: str = "You: ") -> str:
        if self.use_voice:
            try:
                with self.microphone as source:
                    print("[listening...]")
                    audio = self.recognizer.listen(source, timeout=8, phrase_time_limit=12)
                text = self.recognizer.recognize_google(audio)
                print(f"{prompt}{text}")
                return text
            except sr.WaitTimeoutError:
                print("[voice] Didn't hear anything.")
                return ""
            except sr.UnknownValueError:
                print("[voice] Sorry, didn't catch that.")
                return ""
            except Exception as e:
                print(f"[voice] Recognition failed ({e}). Falling back to typed input for this turn.")
                return input(prompt)
        else:
            return input(prompt)
