import json

import httpx2 as httpx
import openai
import pytest

from hanzi_tales.llm import LLM, LLMError, Usage
from hanzi_tales.vocab import words_at
from hanzi_tales.writer import Brief, SceneWriter

BRIEF = Brief("tea", words_at("newest-1"))
GOOD = json.dumps({"sentences": ["我喝茶。"], "choices": ["回家。", "学习。"]})


def writer_replying(content=GOOD, finish="stop", sent=None, **override):
    body = {
        "id": "x",
        "object": "chat.completion",
        "created": 0,
        "model": "m",
        "choices": [
            {
                "index": 0,
                "finish_reason": finish,
                "message": {"role": "assistant", "content": content},
            }
        ],
        "usage": {
            "prompt_tokens": 7,
            "completion_tokens": 3,
            "total_tokens": 10,
            "cost": 0.002,
        },
    } | override

    def handle(request):
        if sent is not None:
            sent.append(json.loads(request.content))
        return httpx.Response(200, json=body)

    http = httpx.Client(transport=httpx.MockTransport(handle))
    client = openai.OpenAI(api_key="fake", base_url="http://test", http_client=http)
    return SceneWriter(LLM("some/model", client))


def test_parses_scene_and_cost():
    sent = []
    scene, usage = writer_replying(sent=sent).write(BRIEF)
    assert scene.sentences == ["我喝茶。"]
    assert usage == Usage(7, 3, 0.002)
    assert sent[0]["provider"] == {"require_parameters": True}
    schema = sent[0]["response_format"]["json_schema"]["schema"]
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize(
    "reply",
    [
        {"finish": "length"},
        {"content": "not json"},
        {"content": None},
        {"choices": None, "error": {"message": "provider down"}},
    ],
)
def test_unusable_answers_raise(reply):
    with pytest.raises(LLMError):
        writer_replying(**reply).write(BRIEF)


def test_missing_key_is_explained(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(LLMError, match="OPENROUTER_API_KEY"):
        LLM()
