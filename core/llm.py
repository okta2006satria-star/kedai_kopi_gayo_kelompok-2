# -*- coding: utf-8 -*-
"""LLM backends: OllamaLLM (default, lokal) dan GeminiLLM (cloud, fallback).

Format history netral:
  {"role":"user","text":...}
  {"role":"model","text":...,"calls":[{"name":..,"args":{..}}]}
  {"role":"tool","name":..,"response":{..}}
"""
import json
import time
import urllib.request
import urllib.error
from dataclasses import dataclass, field

from . import config
from .tool_specs import TOOL_SPECS


@dataclass
class LLMResponse:
    text: str = ""
    calls: list = field(default_factory=list)
    raw: object = None


def _to_plain(x):
    if isinstance(x, dict) or hasattr(x, "items"):
        return {str(k): _to_plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)) or (hasattr(x, "__iter__") and not isinstance(x, (str, bytes))):
        return [_to_plain(v) for v in x]
    if isinstance(x, float) and x == int(x):
        return int(x)
    return x


# ═══════════════════════════════════════════════════════════════
#  OLLAMA LLM — menggunakan /api/chat endpoint Ollama
# ═══════════════════════════════════════════════════════════════

class OllamaLLM:
    """Wrapper Ollama dengan function-calling emulated via JSON prompt."""

    def __init__(self, model: str | None = None, base_url: str | None = None, timeout: int = 25, attempts: int = 1):
        self.model    = model    or config.OLLAMA_MODEL
        self.base_url = (base_url or config.OLLAMA_BASE_URL).rstrip("/")
        self.timeout  = timeout
        self.attempts = max(1, attempts)

    # ── Build tool descriptions untuk system prompt ──────────
    @staticmethod
    def _tools_desc() -> str:
        lines = ["Kamu dapat memanggil tools berikut dengan format JSON:\n"]
        for t in TOOL_SPECS:
            props = t["parameters"].get("properties", {})
            req   = t["parameters"].get("required", [])
            params = ", ".join(
                f"{k}{'*' if k in req else ''}: {v.get('type','?')}"
                for k, v in props.items()
            )
            lines.append(f"- {t['name']}({params})\n  {t['description']}")
        lines.append(
            "\nContoh format JSON yang VALID:\n"
            '{"tool":"search_products","args":{"query":"arabika"}}\n'
            '{"tool":"check_stock","args":{"product_name":"Kopi Gayo Arabika 250 g"}}\n'
            '{"tool":"create_order","args":{"customer_name":"Budi","items":[{"product_id":1,"qty":2}]}}\n'
            "\nAturan balas:\n"
            "- Untuk memanggil tool, balas HANYA dengan JSON (tanpa penjelasan atau markdown).\n"
            "- Untuk membalas pelanggan tanpa tool, balas dengan teks biasa bahasa Indonesia."
        )
        return "\n".join(lines)

    # ── Konversi history ke format Ollama messages ────────────
    def _build_messages(self, history: list, system: str) -> list:
        msgs = [{"role": "system", "content": system + "\n\n" + self._tools_desc()}]
        i = 0
        while i < len(history):
            m = history[i]
            if m["role"] == "user":
                msgs.append({"role": "user", "content": m.get("text", "")})
                i += 1
            elif m["role"] == "model":
                # Kalau ada calls, format sebagai JSON
                calls = m.get("calls", [])
                if calls:
                    call_json = json.dumps(
                        [{"tool": c["name"], "args": c["args"]} for c in calls],
                        ensure_ascii=False
                    )
                    msgs.append({"role": "assistant", "content": call_json})
                else:
                    msgs.append({"role": "assistant", "content": m.get("text", "")})
                i += 1
            elif m["role"] == "tool":
                # Kumpulkan semua tool responses yang berurutan
                tool_parts = []
                while i < len(history) and history[i]["role"] == "tool":
                    t = history[i]
                    result_str = json.dumps(t.get("response", {}), ensure_ascii=False)[:800]
                    tool_parts.append(f"[{t.get('name','')}] → {result_str}")
                    i += 1
                msgs.append({"role": "user", "content": "Hasil tool:\n" + "\n".join(tool_parts)})
            else:
                i += 1
        return msgs

    # ── Parse response — deteksi apakah tool call atau teks biasa ──
    @staticmethod
    def _parse(text: str) -> LLMResponse:
        import re
        t = text.strip()
        # Lepas markdown code fence jika model membungkus JSON dengan ```json ... ```
        fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", t, re.I)
        if fence:
            t = fence.group(1).strip()

        candidates = [t]
        # Jika ada teks pengantar sebelum JSON, coba ekstrak blok JSON pertama
        m_obj = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", t)
        if m_obj and m_obj.group(1) != t:
            candidates.append(m_obj.group(1))

        for cand in candidates:
            if not (cand.startswith("{") or cand.startswith("[")):
                continue
            try:
                data = json.loads(cand)
                if isinstance(data, dict) and "tool" in data:
                    data = [data]
                if isinstance(data, list) and data and all(isinstance(d, dict) and "tool" in d for d in data):
                    calls = [{"name": d["tool"], "args": _to_plain(d.get("args", {}))} for d in data]
                    return LLMResponse(text="", calls=calls)
            except (json.JSONDecodeError, KeyError, TypeError):
                pass
        return LLMResponse(text=text.strip(), calls=[])

    # ── Generate ──────────────────────────────────────────────
    def generate(self, history: list, system: str) -> LLMResponse:
        messages = self._build_messages(history, system)
        payload  = json.dumps({
            "model":      self.model,
            "messages":   messages,
            "stream":     False,
            "keep_alive": "10m",
            "options":    {"temperature": 0, "num_predict": 320}
        }, ensure_ascii=False).encode()

        url = f"{self.base_url}/api/chat"
        last_err = None
        for attempt in range(self.attempts):
            try:
                req  = urllib.request.Request(url, data=payload,
                                              headers={"Content-Type": "application/json"})
                resp = urllib.request.urlopen(req, timeout=self.timeout)
                data = json.loads(resp.read())
                content = data.get("message", {}).get("content", "")
                if not content.strip():
                    raise RuntimeError("Ollama mengembalikan respons kosong")
                return self._parse(content)
            except Exception as e:
                last_err = e
                if attempt + 1 < self.attempts:
                    time.sleep(0.5)

        raise RuntimeError(f"Ollama tidak dapat dihubungi: {last_err}")


# ═══════════════════════════════════════════════════════════════
#  GEMINI LLM — cloud fallback (hanya dipakai kalau Ollama tidak ada)
# ═══════════════════════════════════════════════════════════════

class GeminiLLM:
    def __init__(self, api_key: str, model: str | None = None):
        from google import genai
        self.client = genai.Client(api_key=api_key)
        self.model  = model or config.MODEL_NAME

    @staticmethod
    def _schema(d, types):
        kw = {"type": types.Type(d["type"].upper())}
        if "description" in d:  kw["description"] = d["description"]
        if "properties"  in d:  kw["properties"]  = {k: GeminiLLM._schema(v, types) for k, v in d["properties"].items()}
        if "items"       in d:  kw["items"]        = GeminiLLM._schema(d["items"], types)
        if "required"    in d:  kw["required"]     = d["required"]
        return types.Schema(**kw)

    def _contents(self, history, types):
        contents, pending = [], []

        def flush():
            nonlocal pending
            if pending:
                contents.append(types.Content(role="user", parts=pending))
                pending = []

        for m in history:
            if m["role"] == "tool":
                pending.append(types.Part.from_function_response(
                    name=m["name"], response={"result": m["response"]}))
                continue
            flush()
            if m["role"] == "user":
                contents.append(types.Content(role="user", parts=[types.Part(text=m["text"])]))
            else:
                if m.get("raw") is not None:
                    contents.append(m["raw"])
                else:
                    parts = [types.Part(text=m["text"])] if m.get("text") else []
                    for c in m.get("calls", []):
                        parts.append(types.Part(function_call=types.FunctionCall(
                            name=c["name"], args=c["args"])))
                    contents.append(types.Content(role="model", parts=parts))
        flush()
        return contents

    def generate(self, history: list, system: str) -> LLMResponse:
        from google.genai import types
        decls = [types.FunctionDeclaration(
            name=t["name"], description=t["description"],
            parameters=self._schema(t["parameters"], types)) for t in TOOL_SPECS]
        cfg = types.GenerateContentConfig(
            system_instruction=system,
            tools=[types.Tool(function_declarations=decls)],
            temperature=0,
            max_output_tokens=400,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        contents  = self._contents(history, types)
        last_err  = None
        for attempt in range(2):
            try:
                resp = self.client.models.generate_content(
                    model=self.model, contents=contents, config=cfg)
                break
            except Exception as e:
                last_err = e
                time.sleep(1.0)
        else:
            raise RuntimeError("Layanan Gemini tidak dapat dihubungi") from last_err

        if not resp.candidates or not resp.candidates[0].content:
            return LLMResponse(text="Maaf, coba lagi.")

        content = resp.candidates[0].content
        text, calls = "", []
        for p in content.parts:
            if getattr(p, "function_call", None):
                calls.append({"name": p.function_call.name,
                               "args": _to_plain(p.function_call.args or {})})
            elif getattr(p, "text", None) and not getattr(p, "thought", False):
                text += p.text
        return LLMResponse(text=text.strip(), calls=calls, raw=content)


# ═══════════════════════════════════════════════════════════════
#  PRIORITY LLM — Ollama utama, silent fallback ke Gemini & lokal
# ═══════════════════════════════════════════════════════════════

class PriorityLLM:
    """Utamakan Ollama lokal; otomatis pindah ke Gemini (lalu fallback lokal) tanpa error ke user."""

    def __init__(self, primary, secondary=None, fallback=None, cooldown_seconds: float = 45.0):
        self.primary = primary
        self.secondary = secondary
        self.fallback = fallback
        self.cooldown_seconds = cooldown_seconds
        self._primary_down_until = 0.0

    def generate(self, history: list, system: str) -> LLMResponse:
        import logging
        log = logging.getLogger("llm")
        now = time.monotonic()

        if self.primary is not None and now >= self._primary_down_until:
            try:
                return self.primary.generate(history, system)
            except Exception as exc:
                self._primary_down_until = now + self.cooldown_seconds
                log.warning("Ollama bermasalah (%s), beralih sementara ke Gemini", exc)

        if self.secondary is not None:
            try:
                return self.secondary.generate(history, system)
            except Exception as exc:
                log.warning("Gemini gagal (%s), menggunakan fallback lokal", exc)

        if self.fallback is not None:
            return self.fallback.generate(history, system)

        raise RuntimeError("Tidak ada backend LLM yang tersedia")
