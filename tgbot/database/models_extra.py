"""
database/models_extra.py — Extended ORM models for Task 2 plugins.

All models here supplement the Task 1 schema in models.py.  They are
auto-discovered by init_db() because engine.py imports this module
before calling create_all().

Covers:
- Notes (name/value/type/buttons)
- Custom keyword→reply Filters + buttons
- Warn keyword→auto-warn Filters
- Per-chat Content Locks and Message Restrictions
- Global Ban list + per-chat gban toggle
- Disabled command registry
- Log channel configuration
- Welcome/goodbye media settings + buttons
- Word blacklist
"""

from __future__ import annotations

import enum
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database.engine import Base


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------

class NoteType(int, enum.Enum):
    """
    Message content type for notes, custom filters, and welcome messages.

    Stored as Integer in the database so the value is driver-agnostic
    (avoids Postgres-only ENUM dependencies and simplifies SQLite dev).
    """
    TEXT = 1            # Plain text with optional Markdown
    BUTTON_TEXT = 2     # Text + InlineKeyboard buttons
    STICKER = 3         # Telegram sticker (file_id)
    DOCUMENT = 4        # Any document / file
    PHOTO = 5           # Photo (stores highest-quality file_id)
    AUDIO = 6           # Audio track
    VOICE = 7           # Voice message
    VIDEO = 8           # Video file


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------

class Note(Base):
    """
    A named snippet (text, media, or forwarded message) saved per group.

    Retrieved by /get <name> or the #<name> shortcut.
    If ``is_reply`` is True, ``value`` stores the original message_id to be
    forwarded; otherwise ``value`` holds the note text.
    """

    __tablename__ = "notes"
    __table_args__ = (
        UniqueConstraint("chat_id", "name", name="uq_note_chat_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chats.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Lowercase note name used as the retrieval key.",
    )
    value: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        comment="Note text or original message_id (when is_reply=True).",
    )
    file_id: Mapped[Optional[str]] = mapped_column(
        String(256),
        nullable=True,
        comment="Telegram file_id for non-text note types.",
    )
    is_reply: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="If True, value is a message_id to forward rather than text.",
    )
    has_buttons: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="True when this note has associated inline keyboard buttons.",
    )
    msg_type: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=NoteType.TEXT,
        comment="NoteType integer value determining how the note is sent.",
    )
    created_by: Mapped[Optional[int]] = mapped_column(
        BigInteger,
        nullable=True,
        comment="Telegram user_id of the admin who created this note.",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    buttons: Mapped[list[NoteButton]] = relationship(
        "NoteButton",
        back_populates="note",
        cascade="all, delete-orphan",
        order_by="NoteButton.id",
    )

    def __repr__(self) -> str:
        return f"<Note chat={self.chat_id} name={self.name!r}>"


class NoteButton(Base):
    """Inline keyboard button attached to a Note."""

    __tablename__ = "note_buttons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    note_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("notes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    button_name: Mapped[str] = mapped_column(String(256), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    same_line: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="If True, this button is placed on the same row as the previous one.",
    )

    note: Mapped[Note] = relationship("Note", back_populates="buttons")

    def __repr__(self) -> str:
        return f"<NoteButton note={self.note_id} name={self.button_name!r}>"


# ---------------------------------------------------------------------------
# Custom Filters
# ---------------------------------------------------------------------------

class CustomFilter(Base):
    """
    A keyword → reply mapping stored per chat.

    When any non-admin message contains the keyword (word-boundary match),
    the bot replies with the configured content.
    """

    __tablename__ = "custom_filters"
    __table_args__ = (
        UniqueConstraint("chat_id", "keyword", name="uq_filter_chat_keyword"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chats.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    keyword: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Trigger keyword stored in lowercase.",
    )
    content: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        comment="Reply text or file_id (for media filters).",
    )
    file_id: Mapped[Optional[str]] = mapped_column(
        String(256),
        nullable=True,
        comment="Telegram file_id for non-text filter responses.",
    )
    has_buttons: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    msg_type: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=NoteType.TEXT,
        comment="NoteType integer value for the reply content type.",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    buttons: Mapped[list[FilterButton]] = relationship(
        "FilterButton",
        back_populates="custom_filter",
        cascade="all, delete-orphan",
        order_by="FilterButton.id",
    )

    def __repr__(self) -> str:
        return f"<CustomFilter chat={self.chat_id} keyword={self.keyword!r}>"


class FilterButton(Base):
    """Inline keyboard button attached to a CustomFilter reply."""

    __tablename__ = "filter_buttons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    filter_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("custom_filters.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    button_name: Mapped[str] = mapped_column(String(256), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    same_line: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    custom_filter: Mapped[CustomFilter] = relationship(
        "CustomFilter", back_populates="buttons"
    )


# ---------------------------------------------------------------------------
# Warn Filters (keyword → auto-warn)
# ---------------------------------------------------------------------------

class WarnFilter(Base):
    """
    A keyword that automatically issues a warning when detected in a message.

    Loaded into an in-memory dict on startup for fast O(1) chat lookup.
    The dict is invalidated and reloaded whenever a filter is added/removed.
    """

    __tablename__ = "warn_filters"
    __table_args__ = (
        UniqueConstraint("chat_id", "keyword", name="uq_warnfilter_chat_keyword"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chats.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    keyword: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Trigger keyword (lowercase, matched with word boundaries).",
    )
    reply_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="",
        comment="Optional custom message included with the automated warning.",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    def __repr__(self) -> str:
        return f"<WarnFilter chat={self.chat_id} keyword={self.keyword!r}>"


# ---------------------------------------------------------------------------
# Content Locks (per-chat lock state for 14 message types)
# ---------------------------------------------------------------------------

class LockSettings(Base):
    """
    Per-chat boolean lock state for each of the 14 lockable message types.

    When a type is locked (True), the bot deletes matching messages sent by
    non-admins.  Defaults to all unlocked (False).
    """

    __tablename__ = "lock_settings"

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chats.id", ondelete="CASCADE"),
        primary_key=True,
        comment="One-to-one with Chat.",
    )
    sticker: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    audio: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    voice: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    document: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    video: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    videonote: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    contact: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    photo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    gif: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    url: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    bots: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    forward: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    game: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    location: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    def __repr__(self) -> str:
        return f"<LockSettings chat={self.chat_id}>"


class RestrictionSettings(Base):
    """
    Per-chat boolean restriction state for the four broad restriction categories.

    When a restriction is active (True), non-admins cannot send that class of
    content.  Defaults to all unrestricted (False).
    """

    __tablename__ = "restriction_settings"

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chats.id", ondelete="CASCADE"),
        primary_key=True,
    )
    messages: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="All text messages (includes commands).",
    )
    media: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="Audio, documents, photos, videos, videonotes, voice.",
    )
    other: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="Games, stickers, GIFs.",
    )
    preview: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="Web page link previews.",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    def __repr__(self) -> str:
        return f"<RestrictionSettings chat={self.chat_id}>"


# ---------------------------------------------------------------------------
# Global Bans
# ---------------------------------------------------------------------------

class GlobalBannedUser(Base):
    """
    Users banned globally by the bot owner or sudo users.

    On detection (message or join), the user is kicked from every group
    the bot manages that has gban enforcement enabled.
    """

    __tablename__ = "global_banned_users"

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        comment="Telegram user_id of the globally banned user.",
    )
    name: Mapped[str] = mapped_column(
        String(256),
        nullable=False,
        default="",
        comment="First name or username at the time of the ban.",
    )
    reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Reason for the global ban.",
    )
    banned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    def __repr__(self) -> str:
        return f"<GlobalBannedUser user_id={self.user_id}>"


class ChatGbanToggle(Base):
    """
    Per-chat opt-in/opt-out of global ban enforcement.

    Defaults to enabled (gban_enabled=True).  Group admins can disable gban
    enforcement for their specific group via /gbanstat off.
    """

    __tablename__ = "chat_gban_toggles"

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chats.id", ondelete="CASCADE"),
        primary_key=True,
    )
    gban_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    def __repr__(self) -> str:
        return f"<ChatGbanToggle chat={self.chat_id} enabled={self.gban_enabled}>"


# ---------------------------------------------------------------------------
# Disabled Commands
# ---------------------------------------------------------------------------

class DisabledCommand(Base):
    """
    Commands disabled for regular users in a specific chat.

    Admin-flagged commands (admin_ok=True) still work for admins even when
    present in this table.
    """

    __tablename__ = "disabled_commands"
    __table_args__ = (
        UniqueConstraint("chat_id", "command", name="uq_disabled_chat_command"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chats.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    command: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        comment="Command name without the leading '/' character.",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    def __repr__(self) -> str:
        return f"<DisabledCommand chat={self.chat_id} cmd={self.command!r}>"


# ---------------------------------------------------------------------------
# Log Channel Settings
# ---------------------------------------------------------------------------

class LogChannelSettings(Base):
    """
    Maps a Telegram group to its designated log channel.

    The @loggable decorator reads this table and forwards action strings to
    the configured channel after each moderation event.
    """

    __tablename__ = "log_channel_settings"

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chats.id", ondelete="CASCADE"),
        primary_key=True,
        comment="Group chat_id that owns this log channel configuration.",
    )
    log_channel_id: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
        comment="Telegram channel chat_id where log messages are sent.",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    def __repr__(self) -> str:
        return f"<LogChannelSettings chat={self.chat_id} log={self.log_channel_id}>"


# ---------------------------------------------------------------------------
# Welcome / Goodbye Settings (media-aware extension)
# ---------------------------------------------------------------------------

class WelcomeSettings(Base):
    """
    Extended welcome/goodbye configuration supporting media content types.

    Supplements ``ChatFeatureSettings`` which only stores plain text.
    When ``msg_type`` is not NoteType.TEXT, ``file_id`` is used instead of
    ``message_text`` when sending the welcome/goodbye.
    """

    __tablename__ = "welcome_settings"

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chats.id", ondelete="CASCADE"),
        primary_key=True,
    )

    # Welcome configuration
    welcome_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    welcome_text: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        comment="Welcome message text with optional {variable} placeholders.",
    )
    welcome_file_id: Mapped[Optional[str]] = mapped_column(
        String(256),
        nullable=True,
        comment="Telegram file_id for media-type welcome messages.",
    )
    welcome_msg_type: Mapped[int] = mapped_column(
        Integer, nullable=False, default=NoteType.TEXT
    )
    clean_welcome: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        comment="If True, previous welcome message is deleted on each new join.",
    )
    last_welcome_msg_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        comment="message_id of the last sent welcome message (for clean_welcome).",
    )

    # Goodbye configuration
    goodbye_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    goodbye_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    goodbye_file_id: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    goodbye_msg_type: Mapped[int] = mapped_column(
        Integer, nullable=False, default=NoteType.TEXT
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    welcome_buttons: Mapped[list[WelcomeButton]] = relationship(
        "WelcomeButton",
        back_populates="settings",
        cascade="all, delete-orphan",
        primaryjoin="and_(WelcomeSettings.chat_id == WelcomeButton.chat_id)",
    )

    def __repr__(self) -> str:
        return f"<WelcomeSettings chat={self.chat_id}>"


class WelcomeButton(Base):
    """Inline keyboard button for welcome or goodbye messages."""

    __tablename__ = "welcome_buttons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("welcome_settings.chat_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    msg_kind: Mapped[str] = mapped_column(
        String(10),
        nullable=False,
        comment="Either 'welcome' or 'goodbye' — identifies which message this button belongs to.",
    )
    button_name: Mapped[str] = mapped_column(String(256), nullable=False)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    same_line: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    settings: Mapped[WelcomeSettings] = relationship(
        "WelcomeSettings",
        back_populates="welcome_buttons",
        foreign_keys=[chat_id],
    )


# ---------------------------------------------------------------------------
# Word Blacklist
# ---------------------------------------------------------------------------

class BlacklistEntry(Base):
    """
    A single blacklisted word or phrase for a specific chat.

    Any non-admin message containing the trigger (word-boundary match,
    case-insensitive) is automatically deleted.
    """

    __tablename__ = "blacklist_entries"
    __table_args__ = (
        UniqueConstraint("chat_id", "trigger", name="uq_blacklist_chat_trigger"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("chats.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    trigger: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Blacklisted word or phrase (stored lowercase).",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    def __repr__(self) -> str:
        return f"<BlacklistEntry chat={self.chat_id} trigger={self.trigger!r}>"
