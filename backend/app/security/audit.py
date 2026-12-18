import logging
import json

logger = logging.getLogger("security")


def audit_event(
    event: str,
    user_id: int | None = None,
    detail: str | None = None,
    resource_id: int | None = None
):

    record = {

        "event": event,

        "user_id": user_id,

        "resource_id": resource_id,

        "detail": detail

    }

    logger.warning(
        "SECURITY_AUDIT %s",
        json.dumps(
            record,
            ensure_ascii=False
        )
    )