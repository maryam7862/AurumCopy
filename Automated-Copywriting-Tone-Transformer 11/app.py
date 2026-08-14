"""
Automated Copywriting & Tone Transformer
------------------------------------------
A Flask application that turns a raw product description into
platform-specific marketing copy using the Google Gemini API.
"""

import os

from flask import Flask, request, jsonify, render_template
from dotenv import load_dotenv
from google import genai
from google.genai import types

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------

load_dotenv()

app = Flask(
    __name__,
    static_folder="static",
    template_folder="templates"
)

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")

GEMINI_MODEL_CANDIDATES = [
    "gemini-2.5-flash",
    "gemini-2.5-pro",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
]

VALID_PLATFORMS = {"LinkedIn", "Instagram", "Email"}

DEFAULT_TEMPERATURE = 0.7
DEFAULT_TOP_P = 0.9

TEMPERATURE_RANGE = (0.0, 2.0)
TOP_P_RANGE = (0.0, 1.0)


# ---------------------------------------------------------------------------
# Step 1: Validation
# ---------------------------------------------------------------------------

def validate_input(data):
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
        return (
            False,
            f"Platform must be one of: {', '.join(sorted(VALID_PLATFORMS))}.",
            None,
        )

    if not tone:
        return False, "Tone is required.", None

    try:
        temperature = float(temperature)
    except (TypeError, ValueError):
        return False, "Temperature must be a number.", None

    if not (TEMPERATURE_RANGE[0] <= temperature <= TEMPERATURE_RANGE[1]):
        return (
            False,
            f"Temperature must be between {TEMPERATURE_RANGE[0]} and {TEMPERATURE_RANGE[1]}.",
            None,
        )

    try:
        top_p = float(top_p)
    except (TypeError, ValueError):
        return False, "Top_P must be a number.", None

    if not (TOP_P_RANGE[0] <= top_p <= TOP_P_RANGE[1]):
        return (
            False,
            f"Top_P must be between {TOP_P_RANGE[0]} and {TOP_P_RANGE[1]}.",
            None,
        )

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
    platform_instruction = PLATFORM_INSTRUCTIONS[platform]

    return PROMPT_TEMPLATE.format(
        product_name=product_name,
        product_description=product_description,
        platform=platform,
        tone=tone,
        platform_instruction=platform_instruction,
    )


# ---------------------------------------------------------------------------
# Step 3: Inference Parameter Tuning
# ---------------------------------------------------------------------------

def build_generation_config(temperature, top_p):
    return types.GenerateContentConfig(
        temperature=temperature,
        top_p=top_p,
    )


# ---------------------------------------------------------------------------
# Step 4: Text Generation
# ---------------------------------------------------------------------------

def generate_copy(prompt, generation_config):
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Add it to your environment variables."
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
                raise RuntimeError(
                    "Gemini returned an empty response. Please try again."
                )

            return generated_text.strip()

        except Exception as exc:
            last_error = exc
            continue

    raise RuntimeError(
        f"Unable to generate content with any supported Gemini model. "
        f"Last error: {last_error}"
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/", methods=["GET"])
def home():
    return render_template("index.html")


@app.route("/generate", methods=["POST"])
def generate():
    data = request.get_json(silent=True)

    is_valid, error_message, cleaned = validate_input(data)

    if not is_valid:
        return jsonify({
            "success": False,
            "error": error_message
        }), 400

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
        generated_text = generate_copy(
            prompt,
            generation_config
        )

    except RuntimeError as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

    except Exception as e:
        error_text = str(e)

        if GEMINI_API_KEY and GEMINI_API_KEY in error_text:
            error_text = error_text.replace(
                GEMINI_API_KEY,
                "[hidden]"
            )

        return jsonify({
            "success": False,
            "error": f"Gemini API error: {error_text}"
        }), 502

    return jsonify({
        "success": True,
        "generated_text": generated_text,
        "prompt_used": prompt,
    })


# ---------------------------------------------------------------------------
# Local Development
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
