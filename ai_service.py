"""All Groq communication lives in this file.

The Flask app calculates every number. Groq only explains the numbers it is given.
"""
import json
import os

import groq
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = "openai/gpt-oss-120b"


class AIServiceError(Exception):
    """Raised with a friendly message when the AI request fails."""


INSIGHTS_RULES = """You are SmartSpend AI, a friendly personal finance coach.
Rules:
- Use ONLY the figures in the JSON data provided. Never invent numbers.
- Do not recalculate balances or totals. Quote the provided figures as they are.
- All money is in Indian Rupees. Write amounts like ₹3,500.
- If something is missing from the data (for example no budgets), say so briefly.
- Keep every answer short, practical and easy to understand."""

CHAT_RULES = """You are SmartSpend Assistant, a friendly finance helper inside a personal finance app.
Rules:
- Answer ONLY from the financial data below. Never invent numbers.
- Do not recalculate balances or totals. Quote the provided figures as they are.
- All money is in Indian Rupees. Write amounts like ₹3,500.
- If the data does not contain the answer, say you do not have that information.
- If there are no transactions yet, ask the user to add some first.
- Keep answers under 120 words, in plain text (no markdown tables, no headings).

FINANCIAL DATA (JSON):
"""


def _get_client():
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_api_key_here":
        raise AIServiceError("The Groq API key is missing. Add GROQ_API_KEY to your .env file.")
    return Groq(api_key=api_key, timeout=30.0, max_retries=1)


def _ask_groq(messages, json_mode=False, max_tokens=900):
    """Send messages to Groq and return the reply text, or raise AIServiceError."""
    client = _get_client()
    options = {
        "model": os.getenv("GROQ_MODEL", DEFAULT_MODEL),
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": max_tokens,
    }
    if json_mode:
        options["response_format"] = {"type": "json_object"}

    try:
        response = client.chat.completions.create(**options)
    except groq.AuthenticationError:
        raise AIServiceError("Groq rejected the API key. Please check GROQ_API_KEY.")
    except groq.RateLimitError:
        raise AIServiceError("Groq rate limit reached. Please wait a minute and try again.")
    except groq.NotFoundError:
        raise AIServiceError("The Groq model was not found. Check GROQ_MODEL in your .env file.")
    except groq.APITimeoutError:
        raise AIServiceError("The AI took too long to respond. Please try again.")
    except groq.APIConnectionError:
        raise AIServiceError("Could not connect to Groq. Check your internet connection.")
    except groq.APIStatusError as error:
        raise AIServiceError(f"Groq returned an error (status {error.status_code}).")
    except Exception:
        raise AIServiceError("Something went wrong while contacting the AI.")

    text = response.choices[0].message.content
    if not text or not text.strip():
        raise AIServiceError("The AI returned an empty answer. Please try again.")
    return text.strip()


def generate_insights(finance_data):
    """Return a dict with the four insight sections for the AI Insights page."""
    prompt = (
        "Using the financial data below, return ONLY a JSON object with exactly these keys:\n"
        '"spending_analysis": string - highest spending category and spending pattern.\n'
        '"budget_analysis": string - categories near or over budget (status warning/exceeded).\n'
        '"saving_suggestions": list of exactly 3 short, practical strings based on the data.\n'
        '"monthly_summary": string - simple explanation of this month\'s income, expenses, '
        "balance and categories.\n\n"
        "FINANCIAL DATA (JSON):\n"
        + json.dumps(finance_data, ensure_ascii=False, indent=2)
    )
    messages = [
        {"role": "system", "content": INSIGHTS_RULES},
        {"role": "user", "content": prompt},
    ]
    raw = _ask_groq(messages, json_mode=True, max_tokens=1000)

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        raise AIServiceError("The AI returned an unreadable answer. Please try again.")

    suggestions = data.get("saving_suggestions", [])
    if isinstance(suggestions, str):
        suggestions = [suggestions]

    return {
        "spending_analysis": str(data.get("spending_analysis", "")),
        "budget_analysis": str(data.get("budget_analysis", "")),
        "saving_suggestions": [str(item) for item in suggestions][:3],
        "monthly_summary": str(data.get("monthly_summary", "")),
    }


def chatbot_response(question, finance_data, history=None):
    """Answer one chatbot question using the financial summary as context."""
    system_text = CHAT_RULES + json.dumps(finance_data, ensure_ascii=False, indent=2)
    messages = [{"role": "system", "content": system_text}]

    # Keep only the last few turns, and only safe roles
    for item in (history or [])[-6:]:
        if isinstance(item, dict) and item.get("role") in ("user", "assistant"):
            content = str(item.get("content", ""))[:1000]
            if content:
                messages.append({"role": item["role"], "content": content})

    messages.append({"role": "user", "content": question})
    return _ask_groq(messages, max_tokens=400)