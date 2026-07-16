from __future__ import annotations

from datetime import timezone

from tags_i18n.models import utc_now


def test_utc_now_is_timezone_aware() -> None:
    value = utc_now()
    assert value.tzinfo is not None
    assert value.utcoffset() == timezone.utc.utcoffset(value)
