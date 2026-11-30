"""방(공간)마다 '가장 최근 메시지 번호'를 기억한다.

텔레그램 봇은 채팅 기록을 읽을 수 없으므로, 봇이 받은 메시지(사용자 입력)와 보낸 메시지
번호 중 가장 큰 값을 기억해 둔다. 암송 카드가 아직 채팅방 맨 아래인지 판단할 때 쓴다.
메모리에만 두므로 봇이 재시작하면 비어 있고, 그때는 '모른다'(None)로 본다.

한계: 그룹 토픽에서 봇이 볼 수 없는 메시지(봇에게 메시지 읽기 권한이 없을 때)는 모른다.
"""
from __future__ import annotations

_LAST: dict[tuple[int, int], int] = {}


def note(chat_id: int, thread_id: int | None, message_id: int | None) -> None:
    if not message_id:
        return
    key = (chat_id, thread_id or 0)
    if message_id > _LAST.get(key, 0):
        _LAST[key] = message_id


def last(chat_id: int, thread_id: int | None) -> int | None:
    return _LAST.get((chat_id, thread_id or 0))


def reset() -> None:
    _LAST.clear()


async def track_update(update, context) -> None:
    """모든 업데이트보다 먼저 실행: 사용자가 보낸 새 메시지 번호를 기억."""
    from .common import thread_of
    msg = getattr(update, "message", None)
    if msg is not None and msg.chat:
        note(msg.chat.id, thread_of(msg), msg.message_id)
