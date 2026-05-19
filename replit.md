# Ninja Bot

A fully async, plugin-based Telegram Group Management Bot built in Python (python-telegram-bot v20.7), merging the best features from Marie, WilliamButcherBot, FallenRobot, Shieldy, SpamBayes, SaitamaRobot, Anjani, and YaeMiko.

## Run & Operate

- **Start bot:** uses the "Ninja Bot" workflow (`cd tgbot && python3 main.py`)
- Required secrets: `BOT_TOKEN`, `OWNER_IDS`, `DATABASE_URL`
- Optional env: `LOG_LEVEL`, `BAYES_MIN_CORPUS_SIZE`, `BAYES_SPAM_THRESHOLD`, `CAPTCHA_TIMEOUT_SECONDS`, `RATE_LIMIT_MESSAGES_PER_MINUTE`, `STRICT_GBAN`

## Database Migrations (Alembic)

```bash
cd tgbot
alembic upgrade head                              # apply all pending migrations
alembic revision --autogenerate -m "description" # generate new migration
alembic downgrade -1                              # roll back one step
```

DATABASE_URL is read automatically from the environment. Never hardcode it in alembic.ini.

## Stack

- Python 3.11, python-telegram-bot v20.7 (async, job-queue)
- Database: PostgreSQL + SQLAlchemy 2.0 (asyncpg driver)
- Middleware pipeline: CAS → Bayes → CAPTCHA → Permissions
- Plugin system: auto-discovery via `plugin_loader.py`
- Admin cache: TTLCache(maxsize=2048, ttl=300s) in `chat_status.py`
- Rate limiter: `core/rate_limiter.py` for mass operations (fban, gban)
- Config: `.env` / Replit Secrets

## Where things live

```
tgbot/
├── main.py                   — Entry point
├── config.py                 — Settings (auto-converts DATABASE_URL for asyncpg)
├── alembic.ini               — Alembic migration config
├── alembic/                  — Migration scripts
│   ├── env.py                — Async-aware migration runner
│   └── versions/             — Migration version files
├── core/
│   ├── bot.py                — Application factory
│   ├── plugin_loader.py      — Auto-discovers & loads all plugins/*.py
│   ├── error_handler.py      — Global PTB error handler
│   ├── spam_bayes.py         — Bayesian classifier engine
│   ├── log_channel.py        — Log channel dispatcher
│   ├── rate_limiter.py       — Outgoing API rate limiter (mass ops)
│   └── helpers/
│       ├── chat_status.py    — is_user_admin (TTL-cached), user_admin decorator,
│       │                       bot_admin, can_delete, invalidate_admin_cache()
│       └── extraction.py     — extract_user_and_text()
├── database/
│   ├── engine.py             — Async SQLAlchemy engine + get_session()
│   ├── models.py             — Core schema (Users, Chats, ChatFeatureSettings,
│   │                           WarnEntry with expires_at, ChatMember…)
│   └── models_extra.py       — Extended schema (38 tables total — see list below)
└── plugins/                  — 34 auto-loaded plugins (see below)
```

## All 34 Plugins

### Protection & Anti-Spam (7)
| Plugin | Key Commands | Notes |
|---|---|---|
| `bayes_filter` | /bayes, /bayesstat, /bayesaction, /bayesthreshold | Per-chat Bayesian spam classifier |
| `cas_check` | /cas, /cascheck | Combot Anti-Spam (4M+ known spammers) — runs group=0 |
| `antiflood` | /setflood, /flood | Per-message flood detection |
| `antilinks` | /antilinks, /antilinkaction | Block URLs / Telegram invite links |
| `antiraid` | /antiraid, /raidthreshold, /raidwindow, /raidlockdown, /raidkick | Mass-join detection + fingerprinting |
| `captcha` | /captcha, /setcaptcha (button/math/text) | New-member challenge |
| `global_bans` | /gban, /ungban, /gbanlist | Global ban across all groups |

### Moderation (5)
| Plugin | Key Commands |
|---|---|
| `bans` | /ban, /unban, /kick, /kickme, /tempban |
| `muting` | /mute, /unmute, /tmute |
| `warns` | /warn, /rmwarn, /warns, /warnlimit, /warnaction — warns expire after warn_expiry_days |
| `locks` | /lock, /unlock, /locks (14 content types) |
| `purge` | /purge, /del, /purgefrom, /zombies |

### Admin Tools (4)
| Plugin | Key Commands |
|---|---|
| `admin` | /promote, /demote (cache-invalidating), /pin, /unpin, /invitelink |
| `approve` | /approve, /disapprove, /approved |
| `slowmode` | /slowmode, /tpromote (temporary admin with auto-demotion via JobQueue) |
| `federation` | /newfed, /joinfed, /fban, /funban, /fpromote… |

### Content Management (4)
| Plugin | Key Commands |
|---|---|
| `filters` | /filter, /rmfilter, /filters |
| `blacklist` | /addblacklist, /rmblacklist, /blacklist |
| `notes` | /save, /get, /notes, /clear |
| `rules` | /setrules, /rules, /clearrules |

### Group Experience (5)
| Plugin | Key Commands |
|---|---|
| `welcome` | /setwelcome, /welcome, /setgoodbye |
| `afk` | /afk [reason] — global status, auto-clears on message, notifies mentions |
| `cleanservice` | /cleanservice — inline toggle for join/leave/pin/name service msgs |
| `nightmode` | /nightmode, /nighthours, /nighttimezone |
| `report` | /report, /reports |

### Info & Stats (4)
| Plugin | Key Commands |
|---|---|
| `stats` | /stats — 4-tab panel (Top Members / Daily / Peak Hours / Overview) |
| `health` | /health — Group Health Score 0–100 with component breakdown |
| `userinfo` | /id, /info, /chatinfo, /staff |
| `timezone_cmd` | /settimezone, /mytimezone, /cleartimezone |

### Settings & Config (5)
| Plugin | Key Commands |
|---|---|
| `antispam_panel` | /settings — master inline keyboard panel |
| `backup` | /backup, /restore — export/import all settings as JSON |
| `disable` | /disable, /enable, /disabled |
| `log_channel` | /setlog, /unsetlog |
| `help_menu` | /help, /start — 8-category interactive menu |

## All 38 Database Tables

```
antilink_settings      antiraid_settings      approved_users
bayesian_tokens        blacklist_entries      captcha_pending
chat_feature_settings  chat_feds              chat_gban_toggles
chat_hourly_stats      chat_members           chats
clean_service_settings custom_filters         disabled_commands
fed_admins             fed_bans               federations
filter_buttons         global_banned_users    lock_settings
log_channel_settings   nightmode_settings     note_buttons
notes                  raid_fingerprints      report_settings
restriction_settings   spam_pattern_entries   temp_promotions
user_afk               user_daily_stats       user_timezones
users                  warn_entries           warn_filters
welcome_buttons        welcome_settings
```

## Architecture decisions

- **Middleware pipeline:** CAS(0) → Bayes(1) → CAPTCHA(2) → Permissions(3)…Blacklist(11) → Track(99).
- **Admin caching:** `is_user_admin()` uses TTLCache(2048, 300s). Invalidated on /promote and /demote.
- **Rate limiter:** `core/rate_limiter.py` provides `safe_send()` and `mass_operation()` for bulk API calls.
- **Per-chat feature toggles:** Every plugin reads `ChatFeatureSettings` before acting.
- **Approved user bypass:** Users added via /approve skip all automated filters.
- **Warn expiry:** `WarnEntry.expires_at` — set per-chat with `warn_expiry_days` in `ChatFeatureSettings`.
- **AFK global:** AFK status is per-user (not per-chat) so mentions in any group trigger notifications.
- **Federation propagation:** /fban propagated async via `rate_limiter.mass_operation()`.
- **Anti-raid fingerprinting:** Raid patterns stored in `RaidFingerprint` for future prevention.
- **Temp promotions:** `TempPromotion` + PTB JobQueue; re-scheduled on restart via `slowmode.register()`.
- **Stats portable:** `_track_message()` uses select-then-update/insert (no PostgreSQL-specific ON CONFLICT).
- **Backup/Restore:** JSON export covers all settings, notes, filters, blacklist, nightmode, antilink, antiraid.
- **DATABASE_URL auto-fix:** config.py converts `postgresql://` → `postgresql+asyncpg://` and strips SSL params.

## User preferences

- All code in `tgbot/` directory at workspace root.
- PEP8, type-hinted, fully async code throughout.
- Open-source-ready `.env` config (no hardcoded secrets).
- Button-first UX — all interactive features use inline keyboards.
- i18n deferred to a future phase — all UI currently in English.

## Gotchas

- BOT_TOKEN and OWNER_IDS must be set in Replit Secrets before starting.
- DATABASE_URL is auto-provisioned by Replit PostgreSQL.
- Run `alembic upgrade head` after pulling new code to apply schema changes.
- PTB v20.x `ChatPermissions` uses granular media type fields — NOT `can_send_media_messages`.
- Plugin load order is alphabetical — prefix with numbers if order matters.
- `stats.py` tracking uses `asyncio.create_task()` — tasks may be silently lost if the event loop closes before they complete (acceptable trade-off for non-blocking tracking).
