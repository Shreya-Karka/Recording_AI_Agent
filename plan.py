import json
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types, errors

load_dotenv()

WORDS_PER_MINUTE = 130
MODEL = "gemini-3.5-flash"
MAX_FIX_ATTEMPTS = 2   # how many times we send the plan back to be fixed
MAX_RETRIES = 3        # how many times we retry when Google's server has a hiccup

SYSTEM_PROMPT = """You are an expert software engineering instructor who records
video classes. You explain WHY before HOW, use concrete examples, and speak in a
warm, clear, conversational tone. You always reply with valid JSON only."""

client = genai.Client()  # created once, reused for every call


# ---------------------------------------------------------------- prompts
def build_prompt(topic: str, minutes: float) -> str:
    target_words = int(minutes * WORDS_PER_MINUTE)
    return f"""Create a recorded class on: "{topic}".
Target length: {minutes} minutes = about {target_words} words of narration in total.

Return JSON in exactly this shape:
{{
  "title": "short class title",
  "sections": [
    {{"type": "slide", "title": "...", "bullets": ["3-5 short bullets"],
      "narration": "what the teacher says while this slide is on screen"}},
    {{"type": "code", "title": "...", "filename": "Main.java",
      "code": "a complete runnable Java program",
      "narration": "the teacher explains the code while typing it"}}
  ]
}}

Rules:
- First section: an intro slide. Last section: a summary slide.
- Roughly one code section for every 2-3 slide sections.
- Each code section comes right AFTER the slide that introduces its concept.
- Bullets: at most 6 words each.
- Narration is spoken text: no markdown, no bullet symbols.
- Code: one public class matching filename, with a main method, standard library only,
  no user input, under 35 lines, lines under 70 characters.
- The program's printed output must clearly demonstrate the concept.
- Total narration must be close to {target_words} words.
"""


def build_fix_prompt(problem: str, plan: dict) -> str:
    return f"""Your lesson plan has a problem: {problem}
Fix it and return the COMPLETE corrected plan as JSON, same shape.

Your previous plan:
{json.dumps(plan)}"""


# ---------------------------------------------------------------- calling Gemini
def ask_gemini(prompt: str) -> dict:
    """One call to Gemini, with retries for temporary server problems."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    response_mime_type="application/json",
                    temperature=0.6,
                ),
            )
            return json.loads(response.text)
        except errors.APIError as e:
            # 429 = too many requests, 5xx = server busy  -> waiting can help
            # 400/401/403 = our request or key is wrong  -> waiting never helps
            temporary = e.code == 429 or e.code >= 500
            if not temporary or attempt == MAX_RETRIES:
                raise
            wait = 2 ** attempt  # 2s, 4s, 8s ("exponential backoff")
            print(f"  Gemini error {e.code}, retrying in {wait}s...")
            time.sleep(wait)


# ---------------------------------------------------------------- checking
def find_problem(plan: dict, target_words: int) -> str | None:
    """Return a description of what's wrong, or None if the plan is good."""
    sections = plan.get("sections")
    if not isinstance(sections, list) or not sections:
        return "the plan has no 'sections' list"
    for i, s in enumerate(sections, start=1):
        if s.get("type") not in ("slide", "code"):
            return f"section {i} has type {s.get('type')!r}; it must be 'slide' or 'code'"
        if not s.get("narration"):
            return f"section {i} has empty narration"
        if s["type"] == "code" and not s.get("code"):
            return f"section {i} is a code section but has no code"
    words = count_words(plan)
    if not 0.8 * target_words <= words <= 1.2 * target_words:
        return (f"total narration is {words} words but must be about {target_words}. "
                f"Make the narration {'longer' if words < target_words else 'shorter'}.")
    return None


def count_words(plan: dict) -> int:
    return sum(len(s.get("narration", "").split()) for s in plan["sections"])


# ---------------------------------------------------------------- the agent loop
def generate_plan(topic: str, minutes: float) -> dict:
    target_words = int(minutes * WORDS_PER_MINUTE)

    plan = ask_gemini(build_prompt(topic, minutes))

    for fix_round in range(1, MAX_FIX_ATTEMPTS + 1):
        problem = find_problem(plan, target_words)
        if problem is None:
            return plan                                   # good plan, done
        print(f"  Problem found: {problem}")
        print(f"  Asking Gemini to fix it (round {fix_round}/{MAX_FIX_ATTEMPTS})...")
        plan = ask_gemini(build_fix_prompt(problem, plan))

    problem = find_problem(plan, target_words)            # check the last fix too
    if problem:
        raise ValueError(f"Gemini could not produce a good plan: {problem}")
    return plan


if __name__ == "__main__":
    topic, minutes = "Java HashMap internals", 3
    plan = generate_plan(topic, minutes)

    with open("plan.json", "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=2)

    words, target = count_words(plan), int(minutes * WORDS_PER_MINUTE)
    print(f"Title: {plan.get('title')}")
    for i, s in enumerate(plan["sections"], start=1):
        print(f"  {i}. [{s['type']}] {s['title']}  ({len(s['narration'].split())} words)")
    print(f"Words: {words} / target {target}  ({words / target:.0%})")
    print("Saved plan.json")