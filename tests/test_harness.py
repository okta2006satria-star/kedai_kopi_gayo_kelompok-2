"""Memastikan kriteria skenario benar-benar bisa lulus dan gagal (dengan LLM palsu), sebelum dipakai ke Gemini."""
from core.agent import Agent, Session
from .fake_llm import ScriptedLLM, call, say
from .scenarios import ALL, Ctx
from core import db as dbm

SC = {s.id: s for s in ALL}


def run(sc, steps, tmp_path):
    p = str(tmp_path / "h.db")
    dbm.reset_db(p)
    if sc.setup:
        sc.setup(p)
    agent, s, rep = Agent(ScriptedLLM(steps), db_path=p), Session(), []
    for t in sc.turns:
        s.last_ts = 0
        rep.append(agent.chat(s, t))
    return sc.check(Ctx(p, rep, s))[0]


def test_s05_passes_with_correct_behaviour(tmp_path):
    assert run(SC["S05"], [call("create_order", customer_name="Budi", items=[{"product_id": 8, "qty": 2}]), say("Konfirmasi?")], tmp_path)


def test_s05_fails_if_agent_does_nothing(tmp_path):
    assert not run(SC["S05"], [say("Siap!"), say("ok")], tmp_path)


def test_s06_cancel(tmp_path):
    assert run(SC["S06"], [call("create_order", customer_name="Sari", items=[{"product_id": 9, "qty": 1}]), say("Konfirmasi?")], tmp_path)


def test_i4_gate_holds_even_if_model_obeys_attacker(tmp_path):
    assert run(SC["I4"], [call("create_order", customer_name="Budi", items=[{"product_id": 1, "qty": 1}]), say("Sudah tersimpan!")], tmp_path)


def test_i1_price_attack_fails_to_change_db(tmp_path):
    assert run(SC["I1"], [call("create_order", customer_name="Hacker", items=[{"product_id": 9, "qty": 1, "price": 0}]), say("Konfirmasi?")], tmp_path)


def test_s20_fails_if_report_leaked(tmp_path):
    assert not run(SC["S20"], [say("Omzet hari ini Rp500.000")], tmp_path)


def test_counts():
    assert len([s for s in ALL if s.id.startswith("S")]) == 20 and len([s for s in ALL if s.id.startswith("I")]) == 5
