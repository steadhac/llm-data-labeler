"""Core classification logic — supports Groq and Vertex AI (Gemini) providers."""

import json
import os
import time
import unicodedata

from groq import Groq

PROVIDER = os.getenv("PROVIDER", "groq")  # "groq" or "vertexai"
MODEL = (
    os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    if PROVIDER == "groq"
    else os.getenv("GEMINI_MODEL", "gemini-1.5-pro")
)
PROMPT_PATH = os.path.join(os.path.dirname(__file__), "prompts", "classify.txt")
REQUIRED_FIELDS = {"label", "confidence", "rules_triggered", "reasoning"}
MAX_SAMPLE_CHARS = 2000


def load_prompt_template() -> str:
    with open(PROMPT_PATH) as f:
        return f.read()


def load_guidelines(guidelines_path: str) -> str:
    with open(guidelines_path) as f:
        return f.read()


def sanitize_sample_text(text: str) -> str:
    """Strip control characters and truncate before LLM injection.

    Limits surface area for prompt injection and context overflow.
    Null bytes and C0 control chars are stripped; newlines/tabs kept.
    """
    cleaned = "".join(
        ch for ch in text
        if ch in ("\n", "\t") or not unicodedata.category(ch).startswith("C")
    )
    if len(cleaned) > MAX_SAMPLE_CHARS:
        cleaned = cleaned[:MAX_SAMPLE_CHARS] + " [TRUNCATED]"
    return cleaned


def extract_json(text: str) -> dict:
    """Extract the first balanced JSON object from LLM output."""
    start = text.find("{")
    if start == -1:
        raise ValueError(f"No JSON found in response: {text[:200]}")
    depth = 0
    for i, char in enumerate(text[start:], start):
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                result = json.loads(text[start : i + 1])
                missing = REQUIRED_FIELDS - set(result.keys())
                if missing:
                    raise ValueError(f"LLM response missing fields: {missing}")
                return result
    raise ValueError(f"Unbalanced JSON in response: {text[:200]}")


def classify_sample(
    client,
    template: str,
    guidelines: str,
    topic: str,
    text: str,
    retries: int = 2,
) -> dict:
    """Send one sample to the LLM and return a structured label."""
    prompt = (
        template
        .replace("{guidelines}", guidelines)
        .replace("{topic}", sanitize_sample_text(topic))
        .replace("{text}", sanitize_sample_text(text))
    )

    for attempt in range(retries + 1):
        raw = ""
        try:
            if PROVIDER == "groq":
                response = client.chat.completions.create(
                    model=MODEL,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.0,
                    max_tokens=300,
                )
                raw = response.choices[0].message.content.strip()
            else:  # vertexai
                response = client.generate_content(
                    prompt,
                    generation_config={"temperature": 0.0, "max_output_tokens": 300},
                )
                raw = response.text.strip()

            result = extract_json(raw)
            result["raw_response"] = raw
            return result
        except (json.JSONDecodeError, ValueError) as e:
            if attempt == retries:
                return {
                    "label": "ERROR",
                    "confidence": "LOW",
                    "rules_triggered": [],
                    "reasoning": f"Parse error after {retries + 1} attempts: {e}",
                    "raw_response": raw,
                }
            time.sleep(1)
        except Exception as e:
            return {
                "label": "ERROR",
                "confidence": "LOW",
                "rules_triggered": [],
                "reasoning": f"API error: {e}",
                "raw_response": raw,
            }


def build_client():
    if PROVIDER == "groq":
        api_key = os.environ.get("GROQ_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "GROQ_API_KEY not set. Copy .env.example to .env and add your key."
            )
        return Groq(api_key=api_key)

    elif PROVIDER == "vertexai":
        import vertexai
        from vertexai.generative_models import GenerativeModel

        project = os.environ.get("GCP_PROJECT")
        location = os.environ.get("GCP_LOCATION", "us-central1")
        if not project:
            raise EnvironmentError(
                "GCP_PROJECT not set. Add it to your .env file."
            )
        vertexai.init(project=project, location=location)
        return GenerativeModel(MODEL)

    else:
        raise EnvironmentError(
            f"Unknown PROVIDER '{PROVIDER}'. Set PROVIDER=groq or PROVIDER=vertexai."
        )
