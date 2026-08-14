"""
Automated Copywriting & Tone Transformer
------------------------------------------
A Flask application that turns a raw product description into
platform-specific marketing copy using the Google Gemini API.

This file demonstrates the three core skills required by the assignment:
    1. Dynamic prompt template compilation  -> build_prompt()
    2. Inference parameter tuning            -> build_generation_config()
    3. Text generation                       -> generate_copy()
"""

import os
import time
from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv
from google import genai
from google.genai import types

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------

# Load variables from the .env file (this is where GEMINI_API_KEY lives)
load_dotenv()

app = Flask(__name__)

# The current official Google Gen AI Python SDK is "google-genai".
# The client automatically looks for the GEMINI_API_KEY environment variable,
# but we pass it explicitly so we can give a clear error if it's missing.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

# Some Gemini model names were retired and now return 404s for accounts that
# still have valid API keys. We keep a list of supported candidates and try
# them in order so the app continues to work without changing the user's key.
GEMINI_MODEL_CANDIDATES = [
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-flash-latest",
    "gemini-2.5-flash-lite",
]
GEMINI_MODEL = GEMINI_MODEL_CANDIDATES[0]

# Valid platforms this application supports. Kept as a constant so the
# backend (not just the dropdown in the UI) enforces the allowed values.
VALID_PLATFORMS = {"LinkedIn", "Instagram", "Email"}

# Sensible defaults used if the frontend fails to send a value.
DEFAULT_TEMPERATURE = 0.7
DEFAULT_TOP_P = 0.9

# Gemini's documented valid ranges for these parameters.
TEMPERATURE_RANGE = (0.0, 2.0)
TOP_P_RANGE = (0.0, 1.0)


# ---------------------------------------------------------------------------
# Step 1: Validation
# ---------------------------------------------------------------------------

def validate_input(data):
    """
    Validates the incoming request data.
    Returns (is_valid, error_message_or_None, cleaned_data_or_None).
    """
    if not isinstance(data, dict):
        return False, "Invalid request format.", None

    product_name = str(data.get("product_name", "")).strip()
    product_description = str(data.get("product_description", "")).strip()
    platform = str(data.get("platform", "")).strip()
    tone = str(data.get("tone", "")).strip()
    temperature = data.get("temperature", DEFAULT_TEMPERATURE)
    top_p = data.get("top_p", DEFAULT_TOP_P)

    if not product_name:
        return False, "Product Name is required.", None

    if not product_description:
        return False, "Product Description is required.", None

    if platform not in VALID_PLATFORMS:
        return False, f"Platform must be one of: {', '.join(sorted(VALID_PLATFORMS))}.", None

    if not tone:
        return False, "Tone is required.", None

    # Temperature must be numeric and inside Gemini's valid range.
    try:
        temperature = float(temperature)
    except (TypeError, ValueError):
        return False, "Temperature must be a number.", None
    if not (TEMPERATURE_RANGE[0] <= temperature <= TEMPERATURE_RANGE[1]):
        return False, f"Temperature must be between {TEMPERATURE_RANGE[0]} and {TEMPERATURE_RANGE[1]}.", None

    # Top_P must be numeric and inside Gemini's valid range.
    try:
        top_p = float(top_p)
    except (TypeError, ValueError):
        return False, "Top_P must be a number.", None
    if not (TOP_P_RANGE[0] <= top_p <= TOP_P_RANGE[1]):
        return False, f"Top_P must be between {TOP_P_RANGE[0]} and {TOP_P_RANGE[1]}.", None

    cleaned = {
        "product_name": product_name,
        "product_description": product_description,
        "platform": platform,
        "tone": tone,
        "temperature": temperature,
        "top_p": top_p,
    }
    return True, None, cleaned


# ---------------------------------------------------------------------------
# Step 2: Dynamic Prompt Template Compilation
# ---------------------------------------------------------------------------

# Platform-specific instructions. These change the actual instructions sent
# to Gemini, not just a label shown on the page.
PLATFORM_INSTRUCTIONS = {
    "LinkedIn": (
        "Write professional, business-oriented marketing copy suitable for a "
        "LinkedIn post. Focus on credibility, value for professionals, and a "
        "polished tone appropriate for a business audience."
    ),
    "Instagram": (
        "Write short, engaging, visually-driven marketing copy suitable for an "
        "Instagram caption. Use an energetic, scroll-stopping style, and include "
        "relevant emojis and 3-5 relevant hashtags at the end."
    ),
    "Email": (
        "Write marketing copy suitable for a promotional email. Include a short, "
        "compelling subject line followed by email body text with a clear call "
        "to action."
    ),
}

PROMPT_TEMPLATE = """You are an expert marketing copywriter.

Product Name: {product_name}
Product Description: {product_description}
Target Platform: {platform}
Tone: {tone}

Platform Guidance: {platform_instruction}

Write marketing copy for this product using a {tone} tone. The copy must be
tailored specifically for {platform} and must reflect the platform guidance
above. Return only the marketing copy itself, with no extra commentary or
explanation before or after it."""


def build_prompt(product_name, product_description, platform, tone):
    """
    Dynamically compiles the prompt template using the values the user
    entered. This is the core of the "dynamic prompt template compilation"
    requirement: every argument changes the final prompt text.
    """
    platform_instruction = PLATFORM_INSTRUCTIONS[platform]

    prompt = PROMPT_TEMPLATE.format(
        product_name=product_name,
        product_description=product_description,
        platform=platform,
        tone=tone,
        platform_instruction=platform_instruction,
    )
    return prompt


# ---------------------------------------------------------------------------
# Step 3: Inference Parameter Tuning
# ---------------------------------------------------------------------------

def build_generation_config(temperature, top_p):
    """
    Builds the Gemini generation configuration object from the user-supplied
    Temperature and Top_P values. This is what actually makes those two
    sliders "real" inference parameters rather than decoration.
    """
    return types.GenerateContentConfig(
        temperature=temperature,
        top_p=top_p,
    )


# ---------------------------------------------------------------------------
# Step 4: Text Generation
# ---------------------------------------------------------------------------

def _is_model_not_found_error(error):
    """Return True when the error indicates the model is retired or unavailable."""
    error_text = str(error).lower()
    return (
        "not_found" in error_text
        or "model not found" in error_text
        or "is no longer available" in error_text
        or "not supported for generatecontent" in error_text
    )


def _is_transient_model_error(error):
    """Return True when the service or model is temporarily unavailable."""
    error_text = str(error).lower()
    return (
        "unavailable" in error_text
        or "high demand" in error_text
        or "too many requests" in error_text
        or "rate limit" in error_text
        or "temporarily" in error_text
    )


def generate_copy(prompt, generation_config):
    """
    Sends the dynamic prompt to the Gemini API with the tuned generation
    configuration and returns the generated marketing copy as text.
    """
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Add it to your .env file before "
            "running the application."
        )

    client = genai.Client(api_key=GEMINI_API_KEY)
    last_error = None

    for model_name in GEMINI_MODEL_CANDIDATES:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=generation_config,
            )

            generated_text = getattr(response, "text", None)
            if not generated_text or not generated_text.strip():
                raise RuntimeError("Gemini returned an empty response. Please try again.")

            return generated_text.strip()
        except Exception as exc:
            last_error = exc
            if _is_model_not_found_error(exc):
                continue
            if _is_transient_model_error(exc):
                continue
            continue

    raise RuntimeError(
        f"Unable to generate content with any supported Gemini model. Last error: {last_error}"
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/", methods=["GET"])
def home():
    """Displays the main application page."""
    return render_template("index.html")


@app.route("/generate", methods=["POST"])
def generate():
    """
    Accepts product/platform/tone/temperature/top_p, builds the dynamic
    prompt, calls Gemini, and returns the generated marketing copy as JSON.
    """
    data = request.get_json(silent=True)

    is_valid, error_message, cleaned = validate_input(data)
    if not is_valid:
        return jsonify({"success": False, "error": error_message}), 400

    prompt = build_prompt(
        product_name=cleaned["product_name"],
        product_description=cleaned["product_description"],
        platform=cleaned["platform"],
        tone=cleaned["tone"],
    )

    generation_config = build_generation_config(
        temperature=cleaned["temperature"],
        top_p=cleaned["top_p"],
    )

    try:
        generated_text = generate_copy(prompt, generation_config)
    except RuntimeError as e:
        # Configuration or empty-response errors (e.g. missing API key).
        return jsonify({"success": False, "error": str(e)}), 500
    except Exception as e:
        # Anything from the Gemini API itself (invalid key, network, etc.)
        # We never leak the API key value; we only report a safe message.
        error_text = str(e)
        if GEMINI_API_KEY and GEMINI_API_KEY in error_text:
            error_text = error_text.replace(GEMINI_API_KEY, "[hidden]")
        return jsonify({
            "success": False,
            "error": f"Gemini API error: {error_text}"
        }), 502

    return jsonify({
        "success": True,
        "generated_text": generated_text,
        "prompt_used": prompt,
    })


if __name__ == "__main__":
    app.run(debug=False, threaded=True)
