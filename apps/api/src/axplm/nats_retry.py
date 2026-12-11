from __future__ import annotations

import logging

MAX_DELIVERIES = 5

logger = logging.getLogger(__name__)


async def retry_or_terminate(message, max_deliveries: int = MAX_DELIVERIES) -> bool:
    """실패한 메시지를 지연을 두고 재전달하되, 한도에 이르면 term()으로 멈춘다.

    True면 종료(term)했다는 뜻이다.
    ponytail: 서버 max_deliver·DLQ는 B-PC에서 설정. 영구 실패 메시지가 무한 재전달되는 것을 막는다.
    """
    try:
        delivered = message.metadata.num_delivered
        if delivered >= max_deliveries:
            logger.error("message terminated after %s deliveries", delivered)
            await message.term()
            return True
        await message.nak(delay=min(30, 2**delivered))
    except Exception:  # 소비 루프가 settle 실패로 죽지 않게 한다.
        logger.exception("could not settle failed message")
    return False
