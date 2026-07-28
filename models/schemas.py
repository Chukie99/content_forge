from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Topic:
    id: int | None = None
    title: str = ""
    summary: str = ""
    reason: str = ""
    viral_score: float = 0.0
    category: str = ""
    language: str = "id"
    created_at: datetime = field(default_factory=datetime.now)
    is_used: bool = False


@dataclass
class Script:
    id: int | None = None
    topic_id: int | None = None
    style: str = ""
    content: str = ""
    char_count: int = 0
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class VideoResult:
    id: int | None = None
    title: str = ""
    url: str = ""
    channel: str = ""
    view_count: int = 0
    duration: str = ""
    thumbnail: str = ""
    created_at: datetime = field(default_factory=datetime.now)


@dataclass
class SeoResult:
    id: int | None = None
    topic_id: int | None = None
    title_suggestion: str = ""
    description: str = ""
    tags: str = ""
    hashtags: str = ""
    created_at: datetime = field(default_factory=datetime.now)
