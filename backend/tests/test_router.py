"""Router tests, exercising the deterministic fallback.

The fallback is what runs whenever the model is unreachable, so it has to be good on its
own rather than a token backstop.
"""
from __future__ import annotations

import pytest

from app.agent.router import keyword_route
from app.agent.skills import FALLBACK_SKILL_ID, get_skill, list_skills


@pytest.mark.parametrize("message,expected", [
    ("What's the ARPU for Nagpur?", "revenue"),
    ("estimated revenue in crores", "revenue"),
    ("How many students paid their 2nd EMI?", "finance"),
    ("Auto-pay penetration for Pune", "finance"),
    ("loan eligibility approved percentage", "finance"),
    ("Senior retention rate for Chennai", "retention"),
    ("how many AY2025 students continued", "retention"),
    ("What's the cancellation rate at Latur?", "cancellations"),
    ("how many students dropped out", "cancellations"),
    ("Class-wise breakdown for Bengaluru", "admissions"),
    ("How many admissions this month?", "admissions"),
    ("fresh registrations day on day", "admissions"),
    ("run a custom sql query on the dump", "data-explorer"),
    ("what columns does the finance table have", "data-explorer"),
])
def test_keyword_route(message, expected):
    route = keyword_route(message)
    assert route.skill_id == expected, f"{message!r} -> {route.skill_id} ({route.reason})"


@pytest.mark.parametrize("message", [
    "Tell me a joke",
    "hello",
    "what can you do?",
    "who built you",
])
def test_chit_chat_falls_back_to_knowledge(message):
    assert keyword_route(message).skill_id == FALLBACK_SKILL_ID


def test_route_always_resolves_to_a_real_skill():
    for message in ["", "   ", "?????", "asdkjhasd"]:
        route = keyword_route(message)
        assert get_skill(route.skill_id).skill_id == route.skill_id


def test_route_carries_a_reason():
    route = keyword_route("ARPU for Nagpur")
    assert route.reason
    assert route.method == "keyword"


def test_every_skill_is_reachable_by_its_own_triggers():
    """A trigger that cannot select its own skill is a trigger that does nothing."""
    unreachable = []
    for skill in list_skills():
        if skill.skill_id == FALLBACK_SKILL_ID:
            continue
        for trigger in skill.triggers:
            if keyword_route(trigger).skill_id != skill.skill_id:
                unreachable.append(f"{skill.skill_id}: {trigger!r} -> "
                                   f"{keyword_route(trigger).skill_id}")
    assert not unreachable, "; ".join(unreachable)


def test_an_off_topic_message_gets_the_fixed_reply_and_runs_no_tools(monkeypatch):
    """A model asked for jokes will write jokes; the reply must not come from it."""
    import asyncio
    from app.agent import router as router_mod, runtime
    from app.agent import loop as loop_mod
    from app.core.config import settings

    async def choose(message, history):
        return ("knowledge", "asks for jokes", True)

    async def never(*args, **kwargs):
        raise AssertionError("the agent loop must not run for an off-topic message")

    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(router_mod, "_llm_choice", choose)
    monkeypatch.setattr(loop_mod, "run_loop", never)
    result = asyncio.run(runtime.run_turn("send me some jokes"))
    assert result.text == runtime.OFF_TOPIC_REPLY
    assert result.tool_calls == [] and result.artifacts == []


def test_an_on_topic_choice_is_not_marked_off_topic(monkeypatch):
    import asyncio
    from app.agent import router as router_mod
    from app.core.config import settings

    async def choose(message, history):
        return ("admissions", "registrations", False)

    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(router_mod, "_llm_choice", choose)
    route = asyncio.run(router_mod.route("how many registrations"))
    assert route.skill_id == "admissions" and not route.off_topic


@pytest.mark.parametrize("message, wants_value", [
    ("Is mahine DRR kya hai?", True),
    ("what is today's conversion", True),
    ("kal ka DRR kya tha", True),
    ("DRR ka matlab kya hai?", False),
    ("what does DRR mean", False),
    ("how is ARPU calculated this month", False),
    ("what is DRR", False),
])
def test_a_period_means_the_user_wants_the_number(message, wants_value):
    from app.agent.router import asks_for_a_value
    assert asks_for_a_value(message) is wants_value


def test_a_value_question_sent_to_knowledge_is_rerouted(monkeypatch):
    import asyncio
    from app.agent import router as router_mod
    from app.core.config import settings

    async def choose(message, history):
        return ("knowledge", "definition", False)
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(router_mod, "_llm_choice", choose)
    route = asyncio.run(router_mod.route("Is mahine DRR kya hai?"))
    assert route.skill.skill_id == "admissions"
