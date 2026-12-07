"""LLM palsu untuk menguji alur agen tanpa jaringan. Skrip: daftar fungsi(history)->LLMResponse."""
from core.llm import LLMResponse


class ScriptedLLM:
    def __init__(self, steps):
        self.steps = list(steps)
        self.calls = 0

    def generate(self, history, system):
        self.calls += 1
        step = self.steps.pop(0)
        return step(history) if callable(step) else step


def call(name, **args):
    return LLMResponse(calls=[{"name": name, "args": args}])


def say(text):
    return LLMResponse(text=text)
