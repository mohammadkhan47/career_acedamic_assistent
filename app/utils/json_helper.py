
import json
import re
import time


def get_response_text(response):
    """
    Safely extract text from a LangChain/Groq response.
    """

    content = getattr(response, "content", None)

    if isinstance(content, str):
        return content.strip()

    if isinstance(content, list):
        parts = []

        for item in content:
            if isinstance(item, dict):
                text = item.get("text", "")
                if text:
                    parts.append(str(text))
            elif isinstance(item, str):
                parts.append(item)

        return "\n".join(parts).strip()

    if isinstance(content, dict):
        return json.dumps(content)

    return ""


def extract_json(text):
    """
    Extract a JSON object from the AI response.
    """

    if isinstance(text, dict):
        return text

    if not isinstance(text, str) or not text.strip():
        raise ValueError("The AI returned an empty response.")

    text = re.sub(
        r"```(?:json)?",
        "",
        text,
        flags=re.IGNORECASE
    )

    text = text.replace("```", "").strip()

    decoder = json.JSONDecoder()

    for index, character in enumerate(text):
        if character != "{":
            continue

        try:
            result, _ = decoder.raw_decode(text[index:])

            if isinstance(result, dict):
                return result

        except json.JSONDecodeError:
            continue

    raise ValueError(
        "The AI response did not contain valid JSON. "
        f"Response preview: {text[:500]}"
    )


def generate_valid_json(llm, prompt, max_attempts=2):
    """
    Generate valid JSON using the supplied LLM.

    Handles:
    - Empty responses
    - Markdown JSON
    - Invalid JSON
    - List-based response content
    - Groq response metadata for debugging
    """

    if llm is None:
        raise ValueError("LLM instance is missing.")

    if not prompt or not prompt.strip():
        raise ValueError("The AI prompt is empty.")

    last_error = None

    for attempt in range(max_attempts):

        try:
            current_prompt = prompt

            if attempt > 0:
                current_prompt += """

IMPORTANT: Your previous response was empty or invalid.

Return a complete JSON object now.
Do not return Markdown.
Do not return explanations.
Use double quotes for all keys and string values.
"""

            response = llm.invoke(current_prompt)

            raw_text = get_response_text(response)

            metadata = getattr(
                response,
                "response_metadata",
                {}
            )

            usage = getattr(
                response,
                "usage_metadata",
                {}
            )

            print("\n========== AI JSON DEBUG ==========")
            print("Attempt:", attempt + 1)
            print("Response:", repr(raw_text[:1000]))
            print("Response metadata:", metadata)
            print("Usage metadata:", usage)
            print("==================================\n")

            if not raw_text:
                finish_reason = (
                    metadata.get("finish_reason")
                    or metadata.get("stop_reason")
                    or "Not provided"
                )

                raise ValueError(
                    "The AI returned an empty response. "
                    f"Finish reason: {finish_reason}. "
                    f"Metadata: {metadata}"
                )

            result = extract_json(raw_text)

            if not isinstance(result, dict):
                raise ValueError(
                    "The AI response must be a JSON object."
                )

            return result

        except Exception as error:
            last_error = error

            print(
                f"AI JSON generation attempt "
                f"{attempt + 1} failed: {error}"
            )

            if attempt + 1 < max_attempts:
                time.sleep(1)

    raise ValueError(
        f"JSON generation failed after {max_attempts} attempts: "
        f"{last_error}"
    ) from last_error
