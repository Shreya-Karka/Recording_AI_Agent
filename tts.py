import json
import os
import wave
from abc import ABC, abstractmethod


# ---------------------------------------------------------------- the interface
class TextToSpeech(ABC):
    """Like a Java interface: every voice engine must have a speak() method.
    The rest of the program only knows about THIS class, never about a
    specific engine, so we can swap engines without touching other code."""

    @abstractmethod
    def speak(self, text: str, out_path: str) -> str:
        """Turn text into an audio file. Returns the path of the file it wrote."""


# ---------------------------------------------------------------- engine 1: offline
class Pyttsx3Voice(TextToSpeech):
    """Uses the voice built into your OS (Windows: Microsoft David/Zira).
    Free, offline, no account. Sounds robotic, and it is NOT your voice."""

    def __init__(self, rate: int = 165):
        import pyttsx3
        self.engine = pyttsx3.init()
        self.engine.setProperty("rate", rate)    # speaking speed

    def speak(self, text: str, out_path: str) -> str:
        self.engine.save_to_file(text, out_path)
        self.engine.runAndWait()                 # actually does the work
        return out_path


# ---------------------------------------------------------------- engine 2: online
class GoogleVoice(TextToSpeech):
    """gTTS: free, needs internet, more natural than pyttsx3. Still not your voice."""

    def speak(self, text: str, out_path: str) -> str:
        import time
        from gtts import gTTS
        out_path = out_path.replace(".wav", ".mp3")
        for attempt in range(1, 4):                       # try up to 3 times
            try:
                gTTS(text=text, lang="en", timeout=30).save(out_path)   # give up after 30s
                return out_path
            except Exception as e:
                if attempt == 3:
                    raise
                print(f"    gTTS failed ({type(e).__name__}), retrying in {attempt * 3}s...")
                time.sleep(attempt * 3)

# Later: class ElevenLabsVoice(TextToSpeech) and class XttsVoice(TextToSpeech)
# will clone YOUR voice. Nothing else in the program will need to change.


# ---------------------------------------------------------------- using it
def wav_seconds(path: str) -> float:
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def make_audio(plan: dict, voice: TextToSpeech, out_dir: str) -> list[str]:
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for i, section in enumerate(plan["sections"], start=1):
        path = voice.speak(section["narration"], os.path.join(out_dir, f"{i:02d}.wav"))
        paths.append(path)
        print(f"  {i:02d}. {section['title']} -> {path}")
    return paths


if __name__ == "__main__":
    with open("plan.json", encoding="utf-8") as f:
        plan = json.load(f)

    voice = GoogleVoice()            # swap to GoogleVoice() to compare
    paths = make_audio(plan, voice, "output/audio")

    if all(p.endswith(".wav") for p in paths):
        total = sum(wav_seconds(p) for p in paths)
        print(f"Total audio: {total:.0f} seconds ({total / 60:.1f} min)")