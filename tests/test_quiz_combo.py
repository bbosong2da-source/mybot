"""같은 시각의 성구 퀴즈와 암송 카드를 한 메시지로 (차례로)."""
import pytest

from bot import handlers, jobs, quiz_handlers, recite_handlers
from test_flow import Harness
from test_quiz import ADMIN, VERSES_TXT
from test_recite import COURSE_TXT, NOV7, at, buttons


@pytest.fixture
async def h(monkeypatch):
    recite_handlers.rng.seed(4)
    quiz_handlers.rng.seed(4)
    at(monkeypatch, NOV7, 9)
    h = Harness()
    await h.say("/rva\n" + COURSE_TXT, user=ADMIN, handler=recite_handlers.cmd_recite_add)
    await h.say("/qa\n" + VERSES_TXT, user=ADMIN, handler=quiz_handlers.cmd_quiz_add)
    await h.say("/rv 3", handler=recite_handlers.cmd_recite, args=["3"])
    await h.say("/rv 18-21", handler=recite_handlers.cmd_recite, args=["18-21"])
    await h.say("/q 14-21", handler=quiz_handlers.cmd_quiz, args=["14-21"])
    await h.say("/t off", handler=handlers.cmd_time, args=["off"])
    return h


async def run_hour(h, monkeypatch, hour):
    at(monkeypatch, NOV7, hour)
    before = len(h.bot.sent)
    await jobs.minute_job(h.ctx())
    return h.bot.sent[before:]


async def test_quiz_rides_on_recite_card(h, monkeypatch):
    new = await run_hour(h, monkeypatch, 14)                    # 암송 시간 전: 퀴즈만 따로
    assert len(new) == 1 and "성구 퀴즈" in new[0].text

    new = await run_hour(h, monkeypatch, 18)                    # 둘 다 있는 시각: 메시지 하나
    assert len(new) == 1
    card = new[0]
    assert "계시록 암송</b> ·" in card.text and "📜 이번 시간 퀴즈 (18시)" in buttons(h, card)

    await h.click(card, buttons(h, card)["📜 이번 시간 퀴즈 (18시)"])
    assert "성구 퀴즈</b> · 18시" in card.text and "📖 암송 카드로 돌아가기" in buttons(h, card)
    q = next(x for x in h.repo.questions.values() if x["hour"] == 18)
    opt = next(cb for t, cb in h.buttons(card) if cb.startswith(f"qz:{q['id']}:{q['correct_idx']}"))
    assert opt.endswith(":c")
    await h.click(card, opt)
    assert "정답이에요" in card.text and "📖 암송 카드로 돌아가기" in buttons(h, card)
    assert h.repo.questions[q["id"]]["correct"] is True

    await h.click(card, buttons(h, card)["📖 암송 카드로 돌아가기"])
    assert "계시록 암송</b> ·" in card.text
    assert not any("이번 시간 퀴즈" in t for t in buttons(h, card))   # 푼 퀴즈 버튼은 사라짐


async def test_combined_card_edited_in_place_next_hour(h, monkeypatch):
    card = (await run_hour(h, monkeypatch, 18))[0]
    for label in ("⏭ 바로 시험보기", "👀 정답 보기", "✅ 완벽"):
        await h.click(card, buttons(h, card)[label])
    new = await run_hour(h, monkeypatch, 19)                    # 맨 아래 그대로 → 새 메시지 0개
    assert new == []
    b = buttons(h, card)
    assert "📜 이번 시간 퀴즈 (19시)" in b                       # 19시 퀴즈 버튼이 붙은 카드로 바뀜
    assert "📜 지난 퀴즈 (18시)" in b                           # 안 푼 18시 퀴즈도 계속 풀 수 있음
    order = [t for t, _ in h.buttons(card) if "퀴즈" in t]
    assert order == ["📜 이번 시간 퀴즈 (19시)", "📜 지난 퀴즈 (18시)"]   # 최근 것부터


async def test_quiz_sent_separately_when_typing_question(h, monkeypatch):
    await h.say("/rv 타이핑", handler=recite_handlers.cmd_recite, args=["타이핑"])
    sid = next(iter(h.repo.members))
    for v in h.repo.rverses.values():                            # 모두 외웠고 오늘 복습 → 복습 카드부터
        h.repo.cards[(sid, v["id"])] = {"space_id": sid, "verse_id": v["id"], "box": 1,
                                        "due_date": NOV7, "learned_on": NOV7}
    h.repo.rdays.pop((sid, NOV7), None)
    new = await run_hour(h, monkeypatch, 18)
    assert len(new) == 2
    typed = next(m for m in new if "#V" in m.text)
    assert typed.reply_markup.__class__.__name__ == "ForceReply"
    assert any("성구 퀴즈</b> · 18시" in m.text for m in new)   # 입력창 문제엔 버튼을 못 붙여서 따로
