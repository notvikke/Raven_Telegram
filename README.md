# Ravenn - Telegram Remote PC Assistant

Ravenn bridges Telegram to local AI CLIs on your PC, so you can run Gemini, Claude Code, and Spotify controls remotely from chat.

It is designed as a private, local-first bot with user-level access controls and per-user workspace configuration.

## Features

- Default AI chat: plain text messages run Gemini in safe mode.
- `/g <prompt>`: explicit Gemini safe mode (`--approval-mode plan`).
- `/gf <prompt>`: Gemini full mode (`--approval-mode yolo`).
- `/c <prompt>`: run Claude Code from Telegram.
- Owner lock: only `ALLOWED_USER_ID` can use commands, setup, uploads, and plain-message prompts.
- Guided onboarding: `/setup` supports `skip`, `cancel`, and retry limits for invalid paths.
- File upload flow: send a document/photo with caption `/upload` to save into your configured project path.
- Spotify controls: `/play`, `/pause`, `/skip`, `/nowplaying`.

## Security Model

This bot can execute local CLI tools and access files in your configured workspace, so run it only for yourself.

- `ALLOWED_USER_ID` must be your Telegram numeric user ID.
- If `ALLOWED_USER_ID=0`, strict lock mode is enabled and all users are denied.
- `FULL_ACCESS=True` enables broader Claude permissions (`--dangerously-skip-permissions --add-dir C:\ --add-dir D:\`).
- Keep the bot in private chats/groups you control.

## Prerequisites

- Python 3.10+
- A Telegram bot token from `@BotFather`
- Gemini CLI (optional but recommended for `/g`, `/gf`, and plain-message mode)
- Claude Code CLI (optional, required for `/c`)
- Spotify Developer app credentials (optional, for music commands)

### CLI Setup

1. Install Gemini CLI:
   ```bash
   npm install -g @google/gemini-cli
   ```
2. Install Claude Code:
   ```bash
   npm install -g @anthropic-ai/claude-code
   ```
3. Authenticate once in your terminal:
   ```bash
   gemini
   claude
   ```

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/Ravenn_Telegram.git
   cd Ravenn_Telegram
   ```
2. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create `.env` from template:
   ```bash
   cp .env.example .env
   ```
4. Update `.env` values:
   - `TELEGRAM_BOT_TOKEN=...`
   - `ALLOWED_USER_ID=...`
   - `FULL_ACCESS=True` or `False`
   - `GEMINI_PATH=` (optional executable override)
   - `CLAUDE_PATH=` (optional executable or `cli.js` override)
   - `SPOTIFY_CLIENT_ID=` and `SPOTIFY_CLIENT_SECRET=` (optional)

## First-Time Setup in Telegram

1. Start the bot and send `/setup`.
2. Complete the 3-step wizard:
   - Nickname
   - Project path (required)
   - Extra allowed directories (comma-separated, `none`, or `skip`)
3. Use `/status` to verify your saved profile.

Notes:
- Type `skip` to keep current values.
- Type `cancel` (or `/cancel`) to exit setup.
- Invalid path inputs are limited to 3 attempts per step.

## Command Reference

- `/help`: show command help and auth mode.
- `/g <prompt>`: Gemini safe mode.
- `/gf <prompt>`: Gemini full mode.
- `/c <prompt>`: Claude Code CLI prompt.
- Plain text message: Gemini safe mode.
- `/setup`: onboarding wizard.
- `/status`: view saved profile (nickname, project path, allowed dirs).
- `/setdirs <comma,separated,paths|none>`: update extra allowed directories.
- `/upload`: show upload instructions.
- Upload media with caption `/upload`: save file/photo to project path.
- `/play [query]`: Spotify play/search.
- `/pause`: Spotify pause.
- `/skip`: Spotify next track.
- `/nowplaying`: current track status.
- `/sp_status`: legacy alias for `/nowplaying`.

## Spotify Setup

1. Create an app at <https://developer.spotify.com/dashboard>.
2. Add `http://127.0.0.1:8888/callback` to Redirect URIs.
3. Put `SPOTIFY_CLIENT_ID` and `SPOTIFY_CLIENT_SECRET` in `.env`.
4. Run one Spotify command locally once to finish OAuth:
   ```bash
   python spotify_control.py status
   ```

## Running the Bot

Run directly:
```bash
python telegram_bot.py
```

Or use the included Windows launcher:
```bash
start_telegram_bot.bat
```

## Run on Startup (Windows)

1. Press `Win + R`, run `shell:startup`.
2. Create a shortcut to `start_telegram_bot.bat`.
3. Move the shortcut into the Startup folder.

## Project Structure

- `telegram_bot.py`: Telegram handlers, setup wizard, command routing.
- `ravenn_core.py`: CLI execution, auth checks, path validation, output handling.
- `spotify_control.py`: Spotify Web API helper script.
- `user_config.json`: per-user profile storage.
- `check_env.py`: environment validation helper.
- `tests/`: test suite.

## Dependencies

- `python-telegram-bot`
- `python-dotenv`
- `spotipy`

## License

MIT
