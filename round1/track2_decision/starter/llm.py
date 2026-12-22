"""Ways to get text from a model. Pick one. All return a string.

Ollama (free, local):   pip install ollama ; ollama pull qwen2.5:3b
Mock (no model):        MockLLM(["{...}", "{...}"]) returns scripted replies in order. Label it in your write-up.
"""


def ollama_chat(prompt, model="qwen2.5:3b", schema=None):
    import ollama  # only needed if you use it
    resp = ollama.chat(model=model, messages=[{"role": "user", "content": prompt}],
                       format=schema or "json", options={"temperature": 0})
    return resp["message"]["content"]


class MockLLM:
    """Clearly labelled stand-in for a model. Replies are scripted, so nothing here is tested on a real model."""

    def __init__(self, replies):
        self.replies = list(replies)

    def __call__(self, prompt, **kw):
        return self.replies.pop(0) if self.replies else "{}"
