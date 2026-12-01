import json
import os
import tempfile
import threading
from datetime import datetime, timezone

import anthropic

from src.config import Config
import logging

logger = logging.getLogger(__name__)

# USD per million tokens: (input, output). Thinking tokens are billed as output.
PRICES = {
    'claude-haiku-5-5': (0.10, 0.50),
    'claude-sonnet-5-5': (2.00, 10.00),
    'claude-sonnet-5': (2.00, 10.00),
    'claude-opus-5-5': (4.00, 20.00),
    'claude-haiku-4-5': (1.00, 5.00),
}
# Haiku 5.5 costs more once a single prompt exceeds 100K input tokens
LONG_PROMPT_THRESHOLD = 100_000
LONG_PROMPT_PRICES = {
    'claude-haiku-5-5': (0.50, 2.50),
}
# Used for models missing above, so an unknown model over- rather than under-reports
FALLBACK_PRICE = (4.00, 20.00)

# Lets the API retry a policy refusal on a substitute model inside the same call.
# On models without fallback support the request simply runs on its own.
FALLBACK_BETA = 'server-side-fallback-2026-07-01'


class LLMError(Exception):
    """The model returned no usable text (refusal, empty or truncated reply)"""


class UsageTracker:
    """
    Keeps a running total of estimated API spend in a JSON file

    Anthropic offers no endpoint to read a prepaid credit balance with a normal
    API key, so the bot prices each response's token usage itself. The total
    only covers calls made by this bot.
    """

    _lock = threading.Lock()

    @staticmethod
    def _load():
        if not os.path.exists(Config.LLM_USAGE_FILE):
            return {'total_usd': 0.0, 'since': datetime.now(timezone.utc).isoformat()}
        try:
            with open(Config.LLM_USAGE_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error reading LLM usage file: {e}")
            return {'total_usd': 0.0, 'since': datetime.now(timezone.utc).isoformat()}

    @classmethod
    def record(cls, cost_usd):
        with cls._lock:
            data = cls._load()
            data['total_usd'] = data.get('total_usd', 0.0) + cost_usd
            try:
                directory = os.path.dirname(os.path.abspath(Config.LLM_USAGE_FILE))
                fd, tmp_path = tempfile.mkstemp(dir=directory, suffix='.tmp')
                with os.fdopen(fd, 'w') as f:
                    json.dump(data, f)
                os.replace(tmp_path, Config.LLM_USAGE_FILE)
            except Exception as e:
                logger.error(f"Error saving LLM usage: {e}")

    @classmethod
    def total(cls):
        with cls._lock:
            return cls._load().get('total_usd', 0.0)

    @staticmethod
    def remaining(total_usd):
        """Budget left, or None when no LLM_BUDGET_USD is configured"""
        if Config.LLM_BUDGET_USD is None:
            return None
        return Config.LLM_BUDGET_USD - total_usd


def estimate_cost(model, usage):
    """Estimated USD cost of one response's token usage"""
    input_tokens = usage.input_tokens or 0
    cache_write = getattr(usage, 'cache_creation_input_tokens', None) or 0
    cache_read = getattr(usage, 'cache_read_input_tokens', None) or 0
    output_tokens = usage.output_tokens or 0

    prompt_size = input_tokens + cache_write + cache_read
    if prompt_size > LONG_PROMPT_THRESHOLD and model in LONG_PROMPT_PRICES:
        price_in, price_out = LONG_PROMPT_PRICES[model]
    elif model in PRICES:
        price_in, price_out = PRICES[model]
    else:
        logger.warning(f"No price known for model '{model}', assuming {FALLBACK_PRICE}")
        price_in, price_out = FALLBACK_PRICE

    return (
        input_tokens * price_in
        + cache_write * price_in * 1.25
        + cache_read * price_in * 0.1
        + output_tokens * price_out
    ) / 1_000_000


class LLMClient:
    """Thin wrapper around the Anthropic Messages API that also tracks spend"""

    def __init__(self):
        self.client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)

    def complete(self, model, system, prompt, effort, max_tokens):
        """
        Send one system + user prompt and return the reply text

        Raises:
            LLMError: if the model refused or produced no text
        """
        response = self.client.beta.messages.create(
            model=model,
            max_tokens=max_tokens,
            system=system,
            messages=[{'role': 'user', 'content': prompt}],
            output_config={'effort': effort},
            betas=[FALLBACK_BETA],
            fallbacks='default',
        )

        # response.model is the model that actually answered (it differs
        # when a fallback took over), so price by that one.
        cost = estimate_cost(response.model, response.usage)
        UsageTracker.record(cost)
        logger.info(
            f"LLM call {response.model}: {response.usage.input_tokens} in / "
            f"{response.usage.output_tokens} out tokens, ~${cost:.5f}"
        )

        if response.stop_reason == 'refusal':
            raise LLMError(f"Model refused the request ({response.stop_details})")

        text = ''.join(b.text for b in response.content if b.type == 'text').strip()
        if not text:
            raise LLMError(f"Empty reply (stop_reason={response.stop_reason})")
        if response.stop_reason == 'max_tokens':
            raise LLMError(f"Reply cut off at max_tokens={max_tokens}")

        return text
