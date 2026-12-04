"""요일 루틴은 할 일 쪽('🗓 요일 할 일')에, 연속 기록 없이."""
import datetime as dt

import pytest

from bot import dates, handlers
from test_flow import Harness

MON, TUE, WED = dt.date(2026, 11, 2), dt.date(2026, 11, 3), dt.date(2026, 11, 4)


def on(monkeypatch, day, hour=9):
    monkeypatch.setattr(dates, "today", lambda: day)
    monkeypatch.setattr(dates, "now", lambda: dt.datetime.combine(day, dt.time(hour)))


@pytest.fixture
async def h(monkeypatch):
    on(monkeypatch, MON)
    h = Harness()
    await h.say("/r 영단어\n월수금 운동", handler=handlers.cmd_routine)
    h.rid = {r["title"]: r["id"] for r in h.repo.routines_.values()}
    return h


async def test_weekday_routine_shown_as_task(h):
    lst = await h.say("/l", handler=handlers.cmd_list)
    labels = [t for t, _ in h.buttons(lst)]
    assert labels.index("🐦‍⬛ 오늘의 루틴") < labels.index("🗓 요일 할 일")
    assert "🥚 영단어" in labels and "🥚 운동" in labels
    assert "🐦‍⬛ 루틴 0/1 · 🎓 할 일 0/1" in lst.text             # 운동은 할 일로 집계

    await h.click(lst, h.button(lst, "운동"))
    labels = [t for t, _ in h.buttons(lst)]
    assert "🌾 요일 할 일 완료 (1) ▸" in labels and "🎓 운동" not in labels   # 다 끝내면 접힘
    assert "할 일 1/1" in lst.text and "ALL CLEAR" not in lst.text            # 영단어가 남음
    await h.click(lst, "cx:w")
    labels = [t for t, _ in h.buttons(lst)]
    assert "🔽 요일 할 일 접기" in labels and "🎓 운동" in labels
    await h.click(lst, h.button(lst, "영단어"))
    assert "ALL CLEAR" in lst.text


async def test_no_streak_for_weekday_routine(h, monkeypatch):
    for day in (MON, TUE, WED):
        h.repo.logs.add((h.rid["영단어"], day))
    h.repo.logs |= {(h.rid["운동"], MON), (h.rid["운동"], WED)}
    for r in h.repo.routines_.values():
        r["created_on"] = MON
    on(monkeypatch, WED)
    lst = await h.say("/l", handler=handlers.cmd_list)
    labels = [t for t, _ in h.buttons(lst)]
    assert any(t.startswith("🍋 영단어 🔥3") for t in labels)          # 매일 루틴은 🔥
    assert "🌾 요일 할 일 완료 (1) ▸" in labels                       # 끝낸 요일 할 일은 접힘
    await h.click(lst, "cx:w")
    labels = [t for t, _ in h.buttons(lst)]
    assert "🎓 운동" in labels                                        # 요일 루틴은 🔥 없이

    mgr = await h.say("/r", handler=handlers.cmd_routine)
    assert "영단어 — 매일 · 🔥3" in mgr.text and "운동 — 월수금 · 🗓 할 일 쪽에 표시" in mgr.text
    await h.click(mgr, f"rm:{h.rid['운동']}")
    assert "연속 기록은 세지 않아요" in mgr.text and "🔥" not in mgr.text

    on(monkeypatch, dt.date(2026, 11, 7))                              # 토요일 주간 리포트
    week = await h.say("/w", handler=handlers.cmd_week)
    assert "영단어 — 3/6" in week.text and "🔥" in week.text.split("영단어")[1].split("\n")[0]
    line = next(l for l in week.text.split("\n") if "운동" in l)
    assert "2/3" in line and "🔥" not in line and "(월수금)" in line


async def test_weekday_routine_in_night_check(h, monkeypatch):
    on(monkeypatch, MON, 22)
    msg = await h.bot.send_message(1, "x")
    await h.click(msg, "l:n")
    labels = [t for t, _ in h.buttons(msg)]
    assert "🗓 요일 할 일" in labels and "🥚 운동" in labels
    await h.click(msg, h.button(msg, "운동"))
    assert (h.rid["운동"], MON) in h.repo.logs
    assert not any("운동" in t for t, _ in h.buttons(msg))            # 남은 것만 보임


async def test_not_shown_on_other_days(h, monkeypatch):
    on(monkeypatch, TUE)
    lst = await h.say("/l", handler=handlers.cmd_list)
    labels = [t for t, _ in h.buttons(lst)]
    assert "🗓 요일 할 일" not in labels and not any("운동" in t for t in labels)
