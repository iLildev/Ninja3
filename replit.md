# Ninja Bot

A fully async, plugin-based Telegram Group Management Bot built in Python (python-telegram-bot v20.7), merging the best features from Marie, WilliamButcherBot, FallenRobot, Shieldy, SpamBayes, SaitamaRobot, Anjani, and YaeMiko.

## Run & Operate

- **Start bot:** uses the "Ninja Bot" workflow (`cd tgbot && python3 main.py`)
- Required secrets: `BOT_TOKEN`, `OWNER_IDS`, `DATABASE_URL`
- Optional env: `LOG_LEVEL`, `BAYES_MIN_CORPUS_SIZE`, `BAYES_SPAM_THRESHOLD`, `CAPTCHA_TIMEOUT_SECONDS`, `RATE_LIMIT_MESSAGES_PER_MINUTE`, `STRICT_GBAN`

## Stack

- Python 3.11, python-telegram-bot v20.7 (async, job-queue)
- Database: PostgreSQL + SQLAlchemy 2.0 (asyncpg driver)
- Middleware pipeline: Bayes → CAPTCHA → Permissions
- Plugin system: auto-discovery via `plugin_loader.py`
- Config: `.env` / Replit Secrets

## Where things live

```
tgbot/
├── main.py                   — Entry point
├── config.py                 — Settings (auto-converts DATABASE_URL for asyncpg)
├── core/
│   ├── bot.py                — Application factory
│   ├── plugin_loader.py      — Auto-discovers & loads all plugins/*.py
│   ├── error_handler.py      — Global PTB error handler
│   ├── spam_bayes.py         — Bayesian classifier engine
│   ├── log_channel.py        — Log channel dispatcher
│   └── helpers/
│       ├── chat_status.py    — is_user_admin(), user_admin decorator, bot_admin, can_delete
│       └── extraction.py     — extract_user_and_text()
├── database/
│   ├── engine.py             — Async SQLAlchemy engine + get_session()
│   ├── models.py             — Core schema (Users, Chats, ChatFeatureSettings, WarnEntry…)
│   └── models_extra.py       — Extended schema (Notes, Filters, Locks, Blacklist,
│                               AntiLinkSettings, AntiRaidSettings, ApprovedUser,
│                               Federation, FedAdmin, FedBan, ChatFed, ReportSettings…)
└── plugins/                  — 25 auto-loaded plugins (see below)
```

## All 25 Plugins

### Original (17)
| Plugin | Key Commands |
|---|---|
| `admin` | /promote, /demote, /pin, /unpin, /invitelink |
| `antiflood` | /setflood, /flood |
| `bans` | /ban, /unban, /kick, /kickme, /tempban |
| `bayes_filter` | Auto Bayesian spam detection |
| `blacklist` | /addblacklist, /rmblacklist, /blacklist |
| `captcha` | /captcha, /setcaptcha (button/math/text) |
| `disable` | /disable, /enable, /disabled |
| `filters` | /filter, /rmfilter, /filters |
| `global_bans` | /gban, /ungban, /gbanlist |
| `locks` | /lock, /unlock, /locks (14 content types) |
| `log_channel` | /setlog, /unsetlog |
| `muting` | /mute, /unmute, /tmute |
| `notes` | /save, /get, /notes, /clear |
| `rules` | /setrules, /rules, /clearrules |
| `warns` | /warn, /rmwarn, /warns, /warnlimit, /warnaction |
| `welcome` | /setwelcome, /welcome, /setgoodbye |

### New (8) — merged from SaitamaRobot, Anjani, YaeMiko
| Plugin | Key Commands | Inspired By |
|---|---|---|
| `antilinks` | /antilinks, /antilinkaction | Guardy / SaitamaRobot |
| `antiraid` | /antiraid, /raidthreshold, /raidwindow, /raidlockdown, /raidkick | Shieldy / Anjani |
| `purge` | /purge, /del, /purgefrom, /zombies | SaitamaRobot / YaeMiko |
| `approve` | /approve, /disapprove, /approved, /approval | Rose / SaitamaRobot |
| `report` | /report, /reports | SaitamaRobot / Anjani |
| `userinfo` | /id, /info, /chatinfo, /staff | All major bots |
| `federation` | /newfed, /joinfed, /fban, /funban, /fpromote… | Rose Bot |
| `antispam_panel` | /settings (inline keyboard panel) | Shieldy / Combot |

## Architecture decisions

- **Middleware pipeline:** Bayes → CAPTCHA → Permissions enforced via PTB handler groups (1→2→3…8).
- **Per-chat feature toggles:** Every plugin reads `ChatFeatureSettings` before acting — all features coexist independently.
- **Approved user bypass:** Users added via /approve skip all automated filters (but not manual commands).
- **Federation propagation:** /fban is propagated to all federation chats asynchronously; errors are swallowed per-chat.
- **Anti-raid in-memory:** Join counters reset on bot restart — intentional, since this is real-time detection.
- **DATABASE_URL auto-fix:** config.py converts `postgresql://` → `postgresql+asyncpg://` and strips SSL params for asyncpg compatibility.

## User preferences

- All code in `tgbot/` directory at workspace root.
- PEP8, type-hinted, fully async code throughout.
- Open-source-ready `.env` config (no hardcoded secrets).
- Merge best features from any powerful Telegram bot.

## Gotchas

- BOT_TOKEN and OWNER_IDS must be set in Replit Secrets before starting.
- DATABASE_URL is auto-provisioned by Replit PostgreSQL.
- PTB v20.x `ChatPermissions` uses granular media type fields (`can_send_audios`, `can_send_photos`…) — NOT `can_send_media_messages`.
- Plugin load order is alphabetical — prefix with numbers if order matters.
