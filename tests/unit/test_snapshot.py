# -*- coding: utf-8 -*-
"""快照序列化：无损往返与内容升级不变性。"""

from __future__ import annotations

import json

from iching.services.app_service import AppService, CastRequest
from iching.services.snapshot import (
    reading_to_snapshot,
    snapshot_to_json,
    snapshot_to_reading,
)


def test_snapshot_roundtrip_is_lossless() -> None:
    reading = AppService().cast(CastRequest(question="项目推进", category="career", seed_text="42"))
    restored = snapshot_to_reading(json.loads(snapshot_to_json(reading)))
    assert restored == reading


def test_snapshot_preserves_old_text_after_content_upgrade() -> None:
    reading = AppService().cast(CastRequest(seed_text="20261225"))
    data = reading_to_snapshot(reading)
    original_judgment = data["primary"]["judgment"]
    data["primary"]["judgment"] = "新版内容包修订后的卦辞"
    restored = snapshot_to_reading(data)
    assert restored.primary.judgment == "新版内容包修订后的卦辞"
    assert restored.primary.judgment != original_judgment
    assert restored.focus_texts == reading.focus_texts
