"""채점 방식 '타이핑' 기본값: 암송 단계(주소 보고 / 이어 말하기)에서 답장 입력창이 열린 문제."""
import datetime as dt

import pytest

from bot import handlers, jobs, recite_handlers
from test_flow import Harness
from test_quiz import ADMIN
from test_recite import COURSE_TXT, NOV7, at, buttons


def is_typing_question(m) -> bool:
    return m.reply_markup.__class__.__name__ == "ForceReply" and "#V" in m.text


@pytest.fixture
async def h(monkeypatch):
    recite_handlers.rng.seed(2)
    at(monkeypatch, NOV7, 9)
    h = Harness()
    await h.say("/rva\n" + COURSE_TXT, user=ADMIN, handler=recite_handlers.cmd_recite_add)
    await h.say("/rv 1", handler=recite_handlers.cmd_recite, args=["1"])
    await h.say("/t off", handler=handlers.cmd_time, args=["off"])
    h.sid = next(iter(h.repo.members))
    h.vid = {v["ref"]: v["id"] for v in h.repo.rverses.values()}
    h.body = {v["ref"]: v["body"] for v in h.repo.rverses.values()}
    return h


async def test_board_toggle_grade_mode(h):
    board = await h.say("/rv", handler=recite_handlers.cmd_recite)
    assert "👀 스스로" in board.text and "✔ 👀 스스로 채점" in buttons(h, board)
    await h.click(board, buttons(h, board)["⌨️ 타이핑 채점"])
    assert h.repo.members[h.sid]["grade_mode"] == "type"
    assert "⌨️ 타이핑" in board.text and "✔ ⌨️ 타이핑 채점" in buttons(h, board)
    msg = await h.say("/rv 스스로", handler=recite_handlers.cmd_recite, args=["스스로"])
    assert h.repo.members[h.sid]["grade_mode"] == "self" and "스스로</b>로 바꿨어요" in msg.text


async def test_typing_mode_new_verse_then_review(h, monkeypatch):
    await h.say("/rv 타이핑", handler=recite_handlers.cmd_recite, args=["타이핑"])
    h.repo.cards[(h.sid, h.vid["계 1:3"])] = {"space_id": h.sid, "verse_id": h.vid["계 1:3"], "box": 1,
                                             "due_date": NOV7, "learned_on": NOV7}   # 오늘 복습
    h.repo.rdays.pop((h.sid, NOV7), None)          # 오늘 카드 목록을 복습 포함해서 다시 정하도록
    at(monkeypatch, NOV7, 22)
    await jobs.minute_job(h.ctx())
    card = next(m for m in reversed(h.bot.sent) if "계시록 암송</b> ·" in m.text)
    assert "🆕 새 구절" in card.text and not is_typing_question(card)   # 새 구절 1단계는 버튼 카드
    for _ in range(3):
        await h.click(card, buttons(h, card)["다음 단계 ▶"])          # 4단계로 가면
    q = h.bot.last
    assert is_typing_question(q) and "계 1:1" in q.text                  # 입력창 문제가 새로 오고
    assert card.message_id in h.bot.deleted                              # 버튼 카드는 지움

    result = await h.say(h.body["계 1:1"], reply_to=q)
    assert "정확도 <b>100%</b>" in result.text and q.message_id in h.bot.deleted
    await h.click(result, buttons(h, result)["다음 카드 ▶"])
    q2 = h.bot.last
    assert is_typing_question(q2) and "🔁 복습" in q2.text and "계 1:3" in q2.text
    assert result.message_id in h.bot.deleted
    result2 = await h.say("모름", reply_to=q2)
    assert "못 외움" in result2.text
    await h.click(result2, buttons(h, result2)["확인 ✔"])
    assert "오늘 암송 완료" in result2.text


async def test_typing_mode_quick_test_and_slot(h, monkeypatch):
    await h.say("/rv 타이핑", handler=recite_handlers.cmd_recite, args=["타이핑"])
    await h.say("/rv 14-22", handler=recite_handlers.cmd_recite, args=["14-22"])
    at(monkeypatch, NOV7, 14)
    await jobs.minute_job(h.ctx())
    card = h.bot.last
    await h.click(card, buttons(h, card)["⏭ 바로 시험보기"])            # 바로 시험보기 → 입력창
    q = h.bot.last
    assert is_typing_question(q) and card.message_id in h.bot.deleted
    await h.say(h.body["계 1:1"], reply_to=q)
    assert h.repo.cards[(h.sid, h.vid["계 1:1"])]["box"] == 2           # 이미 아는 구절 (7일)

    # 다음 시간: 더 복습 카드가 바로 입력창 문제로, 맨 아래 이전 카드는 지우고 새로 보냄
    h.repo.cards[(h.sid, h.vid["계 1:2"])] = {"space_id": h.sid, "verse_id": h.vid["계 1:2"], "box": 3,
                                             "due_date": NOV7 + dt.timedelta(days=9), "learned_on": NOV7}
    result = h.bot.last
    at(monkeypatch, NOV7, 15)
    await jobs.minute_job(h.ctx())
    extra = h.bot.last
    assert is_typing_question(extra) and "➕ 더 복습" in extra.text
    assert result.message_id not in h.bot.deleted        # 결과 카드는 기록으로 남김 (맨 아래 카드가 아님)


async def test_typing_mode_exam_starts_with_input(h, monkeypatch):
    await h.say("/rv 타이핑", handler=recite_handlers.cmd_recite, args=["타이핑"])
    msg = await h.say("/rv 시험 1", handler=recite_handlers.cmd_recite, args=["시험", "1"])
    assert msg.reply_markup.__class__.__name__ == "ForceReply" and "#X" in msg.text
    assert "1/4" in msg.text and "계 1:1" in msg.text
    result = await h.say(h.body["계 1:1"], reply_to=msg)
    await h.click(result, buttons(h, result)["다음 절 ⌨️ ▶"])
    assert "#X" in h.bot.last.text and "2/4" in h.bot.last.text

    # 진도판 버튼으로 시작해도 입력창 문제로
    board = await h.say("/rv", handler=recite_handlers.cmd_recite)
    await h.click(board, buttons(h, board)["📝 장별 시험"])
    await h.click(board, next(cb for t, cb in h.buttons(board) if t.startswith("2장")))
    assert board.message_id in h.bot.deleted and "#X" in h.bot.last.text and "계 2:1" in h.bot.last.text


async def test_self_mode_unchanged(h, monkeypatch):
    at(monkeypatch, NOV7, 22)
    await jobs.minute_job(h.ctx())
    card = next(m for m in reversed(h.bot.sent) if "계시록 암송</b> ·" in m.text)
    for _ in range(3):
        await h.click(card, buttons(h, card)["다음 단계 ▶"])
    assert "👀 정답 보기" in buttons(h, card)                            # 스스로 채점은 지금 그대로
