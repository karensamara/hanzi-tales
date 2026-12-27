"""The only module that talks to a model."""

import os
from dataclasses import dataclass

import openai
from pydantic import BaseModel, ConfigDict, ValidationError

# Pinned to a dated version, so results stay comparable between runs.
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash-1214"
BASE_URL = "https://openrouter.ai/api/v1"


class Strict(BaseModel):
    """Base for answer shapes: strict JSON schemas forbid extra fields."""

    model_config = ConfigDict(extra="forbid")


@dataclass(frozen=True)
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0  # US dollars, as reported by OpenRouter

    def __add__(self, other: "Usage") -> "Usage":
        return Usage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cost + other.cost,
        )


class LLMError(RuntimeError):
    """No usable answer: missing key, or a reply that is cut off or malformed."""


class LLM:
    """Any OpenRouter model that supports structured outputs."""

    def __init__(self, model: str = DEFAULT_MODEL, client: openai.OpenAI | None = None):
        self.model = model
        if client is None:
            key = os.environ.get("OPENROUTER_API_KEY")
            if not key:
                raise LLMError("OPENROUTER_API_KEY is not set, see README")
            client = openai.OpenAI(api_key=key, base_url=BASE_URL, timeout=180)
        self.client = client

    def ask[T: BaseModel](
        self, system: str, prompt: str, shape: type[T]
    ) -> tuple[T, Usage]:
        response = self.client.chat.completions.create(
            model=self.model,
            max_tokens=16000,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": shape.__name__.lower(),
                    "strict": True,
                    "schema": shape.model_json_schema(),
                },
            },
            # Only use providers that enforce the schema.
            extra_body={"provider": {"require_parameters": True}},
        )
        # OpenRouter can report a provider failure inside a 200 response.
        if not response.choices:
            raise LLMError(f"no answer: {getattr(response, 'error', 'unknown')}")
        choice = response.choices[0]
        if choice.finish_reason != "stop":
            raise LLMError(f"answer not finished: {choice.finish_reason}")
        try:
            answer = shape.model_validate_json(choice.message.content or "")
        except ValidationError as e:
            raise LLMError("the model returned malformed JSON") from e
        used = response.usage
        if used is None:
            return answer, Usage()
        cost = getattr(used, "cost", None) or 0.0
        return answer, Usage(used.prompt_tokens, used.completion_tokens, cost)
