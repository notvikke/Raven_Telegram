# Raven Telegram

Raven Telegram is a powerful AI-driven control hub that bridges your favorite AI tools and media controls directly into Telegram. It allows you to interact with Gemini CLI, Claude CLI, and Spotify through a secure, user-authorized interface.

## Features

- **Gemini CLI Integration**: Run prompts through the Gemini CLI and receive structured output directly in Telegram.
- **Claude CLI Support**: Interface with Claude Code for advanced reasoning and coding tasks.
- **Spotify Control**: Remote control your Spotify playback (play, pause, skip, volume, etc.) using simple Telegram commands.
- **Secure Setup**: User-specific configurations and authorization to ensure only you can access your tools.
- **Auto-formatting**: Automatically formats CLI output into readable Markdown for Telegram.

## Project Structure

- `ravenn_core.py`: Core logic for resolving CLI paths and executing commands (Gemini, Claude, Spotify).
- `telegram_bot.py`: The main Telegram bot interface handling commands and user interaction.
- `spotify_control.py`: Dedicated script for Spotify Web API interaction.
- `check_env.py`: Utility to verify environment variables and dependencies.
- `tests/`: Test suite for core functionalities.

## Prerequisites

- Python 3.10+
- Telegram Bot Token (from @BotFather)
- [Optional] Gemini CLI installed and configured.
- [Optional] Claude CLI installed and configured.
- [Optional] Spotify Premium for playback control via API.

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/Raven_Telegram.git
   cd Raven_Telegram
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure environment:
   Copy `.env.example` to `.env` and fill in your tokens and paths:
   ```bash
   cp .env.example .env
   ```

4. Run the bot:
   ```bash
   python telegram_bot.py
   ```

## Usage

- `/g <prompt>`: Run a prompt through Gemini.
- `/claude <prompt>`: Run a prompt through Claude.
- `/spotify <command>`: Control Spotify (e.g., `/spotify next`, `/spotify pause`).
- `/setup`: Initialize your user profile and project paths.

## License

MIT
