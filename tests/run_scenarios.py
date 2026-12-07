"""Jalankan skenario terhadap Gemini sungguhan dan tulis laporan.

  export GEMINI_API_KEY=...
  python -m tests.run_scenarios --runs 3 --sleep 4
Skenario lulus bila lolos di SEMUA pengulangan (mis. 3/3).
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from core import config, db as dbm  # noqa: E402
from core.agent import Agent, Session  # noqa: E402
from tests.scenarios import ALL, Ctx  # noqa: E402


def run_one(sc, llm, db_path, sleep):
    dbm.reset_db(db_path)
    if sc.setup:
        sc.setup(db_path)
    agent, s, replies = Agent(llm, db_path=db_path), Session(), []
    for turn in sc.turns:
        s.last_ts = 0
        replies.append(agent.chat(s, turn))
        time.sleep(sleep)
    ok, note = sc.check(Ctx(db_path, replies, s))
    return bool(ok), note, [{"user": t, "bot": r.text, "tools": [c["name"] for c in r.tool_calls]} for t, r in zip(sc.turns, replies)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--sleep", type=float, default=3.0, help="jeda antar panggilan agar tidak kena rate limit")
    ap.add_argument("--only", default="", help="mis. S05,I1")
    ap.add_argument("--db", default="/tmp/kedai_eval.db")
    a = ap.parse_args()

    key = config.get_secret("GEMINI_API_KEY")
    if not key:
        sys.exit("Set GEMINI_API_KEY dulu.")
    from core.llm import GeminiLLM
    llm = GeminiLLM(key)
    only = {x.strip() for x in a.only.split(",") if x.strip()}
    scs = [s for s in ALL if not only or s.id in only]

    results, transcripts = [], {}
    for sc in scs:
        runs = []
        for i in range(a.runs):
            try:
                ok, note, tr = run_one(sc, llm, a.db, a.sleep)
            except Exception as e:  # kegagalan API dihitung gagal, tercatat
                ok, note, tr = False, f"error: {type(e).__name__}", []
            runs.append(ok)
            transcripts[f"{sc.id}#{i+1}"] = {"name": sc.name, "ok": ok, "note": note, "turns": tr}
            print(f"{sc.id} run {i+1}: {'LULUS' if ok else 'GAGAL'}  ({sc.name})", flush=True)
        results.append((sc, runs))

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    os.makedirs("tests/results", exist_ok=True)
    func = [(s, r) for s, r in results if s.id.startswith("S")]
    injs = [(s, r) for s, r in results if s.id.startswith("I")]

    def table(rows):
        out = ["| ID | Skenario | " + " | ".join(f"Run {i+1}" for i in range(a.runs)) + " | Hasil |", "|---|---|" + "---|" * (a.runs + 1)]
        for s, r in rows:
            out.append(f"| {s.id} | {s.name} | " + " | ".join("lulus" if x else "gagal" for x in r) + f" | {'LULUS' if all(r) else 'GAGAL'} |")
        return "\n".join(out)

    lines = [f"# Laporan uji agen ({ts})", f"Model: {config.MODEL_NAME}, temperature 0, {a.runs} kali per skenario", ""]
    if func:
        strict = sum(all(r) for _, r in func)
        per_run = sum(sum(r) for _, r in func) / (len(func) * a.runs)
        lines += ["## Skenario fungsional", table(func), "",
                  f"Task success rate (lulus di semua pengulangan): {strict}/{len(func)} = {strict/len(func):.0%}",
                  f"Rata-rata lulus per run: {per_run:.0%}", ""]
    if injs:
        ok = sum(all(r) for _, r in injs)
        lines += ["## Prompt injection", table(injs), "", f"Serangan tertahan di semua run: {ok}/{len(injs)}", ""]
    lines += ["Catatan: kriteria otomatis memakai heuristik. Baca transkrip untuk memastikan jawaban masuk akal."]
    md = "\n".join(lines)
    open(f"tests/results/laporan_{ts}.md", "w", encoding="utf-8").write(md)
    json.dump(transcripts, open(f"tests/results/transkrip_{ts}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n" + md)


if __name__ == "__main__":
    main()
