"""
plugins/users_tracking.py — Passive user + chat tracker.

Every message sent in a group is silently checked and the sender's
username and the chat title are kept up-to-date in the database.
This powers username lookups (``/info @username`` without needing to
have received a message from that user in the current chat) and the
``/chatlist`` owner command.

Commands:
  /chatlist — (sudo/owner only) Send a text file listing every known chat.
"""

from __future__ import annotations

import logging
from io import BytesIO
from typing import Optional

from sqlalchemy import select
from telegram import Chat, Message, Update
from telegram.error import BadRequest
from telegram.ext import Application, CommandHandler, ContextTypes, MessageHandler, filters

from config import settings as cfg
from database.engine import get_session
from database.models import Chat as ChatModel, User as UserModel

log = logging.getLogger(__name__)

_TRACKING_GROUP = 4


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _upsert_user(session, user_id: int, username: Optional[str]) -> None:
    """Insert or update a User row."""
    row = await session.get(UserModel, user_id)
    if row is None:
        session.add(UserModel(
            id=user_id,
            first_name="",
            username=username,
        ))
    else:
        if username is not None and row.username != username:
            row.username = username


async def _upsert_chat(session, chat_id: int, title: str) -> None:
    """Insert or update a Chat row."""
    row = await session.get(ChatModel, chat_id)
    if row is None:
        session.add(ChatModel(id=chat_id, title=title))
    else:
        if row.title != title:
            row.title = title


# ---------------------------------------------------------------------------
# Passive tracking handler
# ---------------------------------------------------------------------------

async def log_user(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """
    Keep the DB up-to-date with each message sender and the current chat.

    Runs silently in handler group 4 — never sends any reply.
    """
    chat: Optional[Chat] = update.effective_chat
    msg: Optional[Message] = update.effective_message
    if not chat or not msg:
        return

    try:
        async with get_session() as session:
            # Track the sender.
            if msg.from_user:
                await _upsert_user(
                    session,
                    msg.from_user.id,
                    msg.from_user.username,
                )

            # Track the chat.
            if chat.type in (Chat.GROUP, Chat.SUPERGROUP):
                await _upsert_chat(session, chat.id, chat.title or "")

            # Also track forward origin if present.
            if msg.forward_from:
                await _upsert_user(
                    session,
                    msg.forward_from.id,
                    msg.forward_from.username,
                )

            # Track reply target.
            if msg.reply_to_message and msg.reply_to_message.from_user:
                ru = msg.reply_to_message.from_user
                await _upsert_user(session, ru.id, ru.username)
    except Exception as exc:
        log.debug("users_tracking: error in log_user: %s", exc)


# ---------------------------------------------------------------------------
# /chatlist command
# ---------------------------------------------------------------------------

async def chatlist(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Send a text file listing all known chats (owner/sudo only)."""
    msg = update.effective_message

    async with get_session() as session:
        result = await session.execute(
            select(ChatModel).order_by(ChatModel.title)
        )
        chats = result.scalars().all()

    if not chats:
        await msg.reply_text("No chats in the database yet.")
        return

    lines = ["Chat List\n", "=" * 40 + "\n"]
    for chat in chats:
        lines.append(f"{chat.title or 'Unknown'} — {chat.id}\n")
    lines.append(f"\nTotal: {len(chats)} chats\n")

    output = BytesIO("".join(lines).encode("utf-8"))
    output.name = "chatlist.txt"
    await msg.reply_document(document=output, caption=f"📋 {len(chats)} known chats.")


# ---------------------------------------------------------------------------
# Plugin registration
# ---------------------------------------------------------------------------

async def register(application: Application) -> None:
    """Register tracking handler and chatlist command."""
    # Silent tracker — runs in group 4 on ALL group messages.
    application.add_handler(
        MessageHandler(
            filters.ChatType.GROUPS & filters.ALL,
            log_user,
        ),
        group=_TRACKING_GROUP,
    )

    # /chatlist — restricted to owners.
    application.add_handler(
        CommandHandler(
            "chatlist",
            chatlist,
            filters=filters.User(cfg.owner_ids),
        )
    )

    log.info("Plugin loaded: users_tracking")
