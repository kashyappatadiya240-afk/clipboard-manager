from dataclasses import dataclass


@dataclass
class ClipboardItem:
    id: int
    content: str | None
    content_type: str
    created_at: str
    is_pinned: bool = False
    image_path: str | None = None
    image_hash: str | None = None
