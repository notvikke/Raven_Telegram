import os
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

from ravenn_core import (
    CoreCommandResult,
    format_markdownv2_codeblock,
    get_user_config,
    is_authorized_user,
    parse_and_validate_allowed_dirs,
    run_claude,
    run_gemini,
    run_spotify,
    save_user_config,
    split_text_chunks,
    validate_directory,
)

load_dotenv(override=True)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
ALLOWED_USER_ID = int(os.getenv("ALLOWED_USER_ID", "0"))
FULL_ACCESS = os.getenv("FULL_ACCESS", "True").lower() == "true"
RAVENN_DEBUG = os.getenv("RAVENN_DEBUG", "False").lower() == "true"

SETUP_NICKNAME, SETUP_PROJECT_PATH, SETUP_ALLOWED_DIRS = range(3)


def debug_log(message: str) -> None:
    if RAVENN_DEBUG:
        print(f"[DEBUG] {message}")


def unauthorized_message() -> str:
    return "You are not authorized to use this Ravenn instance."


async def ensure_authorized(update: Update) -> bool:
    user = update.effective_user
    user_id = user.id if user else 0
    debug_log(f"Incoming user_id={user_id}, allowed={ALLOWED_USER_ID}")

    if is_authorized_user(user_id, ALLOWED_USER_ID):
        return True

    if update.effective_message:
        await update.effective_message.reply_text(unauthorized_message())
    return False


async def send_cli_output(update: Update, text: str) -> None:
    for chunk in split_text_chunks(text, chunk_size=3200):
        await update.effective_message.reply_text(
            format_markdownv2_codeblock(chunk),
            parse_mode=ParseMode.MARKDOWN_V2,
        )


async def send_core_result(update: Update, result: CoreCommandResult) -> None:
    if not result.text:
        await update.effective_message.reply_text("No output returned.")
        return
    await send_cli_output(update, result.text)


def extract_prompt(args: list[str]) -> str:
    return " ".join(args).strip()


async def g_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_authorized(update):
        return

    prompt = extract_prompt(context.args)
    if not prompt:
        await update.effective_message.reply_text("Usage: /g <prompt>")
        return

    await update.effective_chat.send_action(ChatAction.TYPING)
    result = await run_gemini(
        prompt=prompt,
        user_id=update.effective_user.id,
        yolo=False,
        env=os.environ.copy(),
        allowed_user_id=ALLOWED_USER_ID,
    )
    await send_core_result(update, result)


async def gf_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_authorized(update):
        return

    prompt = extract_prompt(context.args)
    if not prompt:
        await update.effective_message.reply_text("Usage: /gf <prompt>")
        return

    await update.effective_chat.send_action(ChatAction.TYPING)
    result = await run_gemini(
        prompt=prompt,
        user_id=update.effective_user.id,
        yolo=True,
        env=os.environ.copy(),
        allowed_user_id=ALLOWED_USER_ID,
    )
    await send_core_result(update, result)


async def c_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_authorized(update):
        return

    prompt = extract_prompt(context.args)
    if not prompt:
        await update.effective_message.reply_text("Usage: /c <prompt>")
        return

    await update.effective_chat.send_action(ChatAction.TYPING)
    result = await run_claude(prompt=prompt, env=os.environ.copy(), full_access=FULL_ACCESS)
    await send_core_result(update, result)


async def play_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_authorized(update):
        return

    query = extract_prompt(context.args) if context.args else None
    output = await run_spotify("play", query=query)
    await send_cli_output(update, output)


async def pause_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_authorized(update):
        return

    output = await run_spotify("pause")
    await send_cli_output(update, output)


async def skip_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_authorized(update):
        return

    output = await run_spotify("skip")
    await send_cli_output(update, output)


async def nowplaying_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_authorized(update):
        return

    output = await run_spotify("status")
    await send_cli_output(update, output)


async def sp_status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await nowplaying_command(update, context)


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_authorized(update):
        return

    config = get_user_config(update.effective_user.id)
    if not config:
        await update.effective_message.reply_text("You have not set up your profile yet. Use /setup to get started.")
        return

    profile_text = (
        f"Nickname: {config.get('nickname', 'User')}\n"
        f"Project Path: {config.get('project_path', 'Not set')}\n"
        f"Allowed Directories: {config.get('allowed_dirs') or 'None'}\n"
        f"Session ID: user_{update.effective_user.id}"
    )
    await update.effective_message.reply_text(profile_text)


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    locked_note = (
        "Auth mode: strict lock (ALLOWED_USER_ID=0 denies all users)."
        if ALLOWED_USER_ID == 0
        else f"Auth mode: locked to Telegram user ID {ALLOWED_USER_ID}."
    )

    help_text = (
        "Ravenn Telegram Commands\n\n"
        "AI Modes:\n"
        "/g <prompt> - Gemini safe mode\n"
        "/gf <prompt> - Gemini full mode\n"
        "/c <prompt> - Claude CLI\n"
        "(Plain message) - Gemini safe mode\n\n"
        "Project & Files:\n"
        "/setup - onboarding wizard\n"
        "/status - show profile\n"
        "/setdirs <comma,separated,paths|none> - update allowed dirs\n"
        "/upload - shows upload instructions\n"
        "Upload flow: send document/photo with caption /upload\n\n"
        "Spotify:\n"
        "/play [query], /pause, /skip, /nowplaying\n"
        "Legacy alias: /sp_status\n\n"
        f"{locked_note}"
    )
    await update.effective_message.reply_text(help_text)


async def setdirs_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_authorized(update):
        return

    config = get_user_config(update.effective_user.id)
    if not config:
        await update.effective_message.reply_text("You have not set up your profile yet. Use /setup to get started.")
        return

    raw_dirs = extract_prompt(context.args)
    if not raw_dirs:
        await update.effective_message.reply_text("Usage: /setdirs <comma,separated,paths|none>")
        return

    allowed_dirs, error = parse_and_validate_allowed_dirs(raw_dirs)
    if error:
        await update.effective_message.reply_text(f"Error: {error}")
        return

    config["allowed_dirs"] = allowed_dirs or ""
    save_user_config(update.effective_user.id, config)
    await update.effective_message.reply_text(
        f"Allowed directories updated: {config['allowed_dirs'] or 'None'}"
    )


async def upload_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not await ensure_authorized(update):
        return

    await update.effective_message.reply_text(
        "To upload, send a document or photo with caption /upload.\n"
        "The file will be saved to your configured project path."
    )


async def setup_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    if not await ensure_authorized(update):
        return ConversationHandler.END

    existing = get_user_config(update.effective_user.id) or {}
    context.user_data["setup_existing"] = existing
    context.user_data["setup_nickname"] = existing.get("nickname", "User")
    context.user_data["project_attempts"] = 0
    context.user_data["dirs_attempts"] = 0

    intro = (
        "Setup Wizard\n"
        "Type 'cancel' any time to stop.\n\n"
        "Step 1/3 - Nickname\n"
        f"Current: {existing.get('nickname', 'User')}\n"
        "Enter a nickname, or type 'skip' to keep current."
    )
    await update.effective_message.reply_text(intro)
    return SETUP_NICKNAME


async def setup_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.effective_message.reply_text("Setup cancelled. Your existing configuration was not changed.")
    return ConversationHandler.END


def _is_cancel_text(text: str) -> bool:
    return text.strip().lower() in {"cancel", "/cancel"}


async def setup_nickname(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = (update.effective_message.text or "").strip()
    if _is_cancel_text(text):
        return await setup_cancel(update, context)

    existing = context.user_data.get("setup_existing", {})
    if text.lower() == "skip":
        nickname = existing.get("nickname", "User")
    else:
        nickname = text

    if not nickname:
        await update.effective_message.reply_text("Nickname cannot be empty. Please try again.")
        return SETUP_NICKNAME

    context.user_data["setup_nickname"] = nickname
    await update.effective_message.reply_text(
        "Step 2/3 - Project Path\n"
        f"Current: {existing.get('project_path', 'Not set')}\n"
        "Provide the full path to your project folder, or type 'skip' to keep current."
    )
    return SETUP_PROJECT_PATH


async def setup_project_path(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = (update.effective_message.text or "").strip()
    if _is_cancel_text(text):
        return await setup_cancel(update, context)

    existing = context.user_data.get("setup_existing", {})
    attempts = int(context.user_data.get("project_attempts", 0))

    if text.lower() == "skip" and existing.get("project_path"):
        context.user_data["setup_project_path"] = existing.get("project_path")
    else:
        normalized, error = validate_directory(text)
        if error:
            attempts += 1
            context.user_data["project_attempts"] = attempts
            if attempts >= 3:
                await update.effective_message.reply_text(f"{error}\nSetup cancelled after 3 failed attempts.")
                return ConversationHandler.END
            await update.effective_message.reply_text(f"{error}\nPlease try again ({attempts}/3).")
            return SETUP_PROJECT_PATH
        context.user_data["setup_project_path"] = normalized

    await update.effective_message.reply_text(
        "Step 3/3 - Extra Allowed Directories\n"
        f"Current: {existing.get('allowed_dirs') or 'None'}\n"
        "Enter comma-separated folders, 'none' to clear, or 'skip' to keep current."
    )
    return SETUP_ALLOWED_DIRS


async def setup_allowed_dirs(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = (update.effective_message.text or "").strip()
    if _is_cancel_text(text):
        return await setup_cancel(update, context)

    existing = context.user_data.get("setup_existing", {})
    attempts = int(context.user_data.get("dirs_attempts", 0))

    if text.lower() == "skip":
        allowed_dirs = existing.get("allowed_dirs", "")
    else:
        parsed_dirs, error = parse_and_validate_allowed_dirs(text)
        if error:
            attempts += 1
            context.user_data["dirs_attempts"] = attempts
            if attempts >= 3:
                await update.effective_message.reply_text(f"{error}\nSetup cancelled after 3 failed attempts.")
                return ConversationHandler.END
            await update.effective_message.reply_text(f"{error}\nPlease try again ({attempts}/3).")
            return SETUP_ALLOWED_DIRS
        allowed_dirs = parsed_dirs or ""

    project_path = context.user_data.get("setup_project_path")
    nickname = context.user_data.get("setup_nickname", "User")

    if not project_path:
        await update.effective_message.reply_text("Project path is required. Run /setup again.")
        return ConversationHandler.END

    user_config = {
        "nickname": nickname,
        "project_path": project_path,
        "allowed_dirs": allowed_dirs,
    }
    save_user_config(update.effective_user.id, user_config)

    done = (
        "Setup Complete\n"
        f"Nickname: {nickname}\n"
        f"Project Path: {project_path}\n"
        f"Allowed Directories: {allowed_dirs or 'None'}\n\n"
        "Try next: /g <prompt>, /gf <prompt>, /c <prompt>"
    )
    await update.effective_message.reply_text(done)
    return ConversationHandler.END


def _sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    return re.sub(r"[^\w.\-]", "_", base)


def _collision_safe_path(base_dir: Path, filename: str) -> Path:
    candidate = base_dir / filename
    if not candidate.exists():
        return candidate

    stem = candidate.stem
    suffix = candidate.suffix
    for idx in range(1, 1000):
        alt = base_dir / f"{stem}_{idx}{suffix}"
        if not alt.exists():
            return alt
    return base_dir / f"{stem}_{int(time.time())}{suffix}"


async def upload_media_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return

    caption = (message.caption or "").strip().lower()
    if not caption.startswith("/upload"):
        return

    if not await ensure_authorized(update):
        return

    config = get_user_config(update.effective_user.id)
    if not config:
        await message.reply_text("You have not set up your profile yet. Use /setup to get started.")
        return

    project_path = Path(config.get("project_path", ""))
    if not project_path.exists() or not project_path.is_dir():
        await message.reply_text("Your configured project path is invalid. Please run /setup again.")
        return

    saved_paths: list[Path] = []

    if message.document:
        filename = _sanitize_filename(message.document.file_name or f"document_{message.document.file_id}")
        target_path = _collision_safe_path(project_path, filename)
        file_obj = await context.bot.get_file(message.document.file_id)
        await file_obj.download_to_drive(custom_path=str(target_path))
        saved_paths.append(target_path)

    if message.photo:
        photo = message.photo[-1]
        filename = _sanitize_filename(f"photo_{int(time.time())}_{photo.file_unique_id}.jpg")
        target_path = _collision_safe_path(project_path, filename)
        file_obj = await context.bot.get_file(photo.file_id)
        await file_obj.download_to_drive(custom_path=str(target_path))
        saved_paths.append(target_path)

    if not saved_paths:
        await message.reply_text("No document or photo found with /upload caption.")
        return

    lines = [f"Saved {len(saved_paths)} file(s) to your project path:"]
    lines.extend(str(p.name) for p in saved_paths)
    await message.reply_text("\n".join(lines))


async def plain_message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.effective_message
    if not message:
        return

    text = (message.text or "").strip()
    if not text:
        return

    if not await ensure_authorized(update):
        return

    if not get_user_config(update.effective_user.id):
        await message.reply_text("You have not set up your profile yet. Use /setup to get started.")
        return

    await update.effective_chat.send_action(ChatAction.TYPING)
    result = await run_gemini(
        prompt=text,
        user_id=update.effective_user.id,
        yolo=False,
        env=os.environ.copy(),
        allowed_user_id=ALLOWED_USER_ID,
    )
    await send_core_result(update, result)


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    if isinstance(update, Update) and update.effective_message:
        await update.effective_message.reply_text("An unexpected error occurred while processing your request.")


def build_application() -> Application:
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN not found in .env file.")

    app = Application.builder().token(TOKEN).build()

    setup_conv = ConversationHandler(
        entry_points=[CommandHandler("setup", setup_start)],
        states={
            SETUP_NICKNAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, setup_nickname),
            ],
            SETUP_PROJECT_PATH: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, setup_project_path),
            ],
            SETUP_ALLOWED_DIRS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, setup_allowed_dirs),
            ],
        },
        fallbacks=[CommandHandler("cancel", setup_cancel)],
        conversation_timeout=120,
        name="setup_conversation",
        persistent=False,
    )

    app.add_handler(setup_conv)
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("g", g_command))
    app.add_handler(CommandHandler("gf", gf_command))
    app.add_handler(CommandHandler("c", c_command))
    app.add_handler(CommandHandler("play", play_command))
    app.add_handler(CommandHandler("pause", pause_command))
    app.add_handler(CommandHandler("skip", skip_command))
    app.add_handler(CommandHandler("nowplaying", nowplaying_command))
    app.add_handler(CommandHandler("sp_status", sp_status_command))
    app.add_handler(CommandHandler("status", status_command))
    app.add_handler(CommandHandler("setdirs", setdirs_command))
    app.add_handler(CommandHandler("upload", upload_command))

    media_filter = (filters.Document.ALL | filters.PHOTO) & ~filters.UpdateType.EDITED_MESSAGE
    app.add_handler(MessageHandler(media_filter, upload_media_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, plain_message_handler))

    app.add_error_handler(error_handler)
    return app


def main() -> None:
    app = build_application()
    print("Ravenn Telegram bot is running...")
    if ALLOWED_USER_ID == 0:
        print("Auth mode: strict lock (ALLOWED_USER_ID=0 denies all users).")
    else:
        print(f"Allowed User ID: {ALLOWED_USER_ID}")
    print("Commands: /help, /setup, /g, /gf, /c, /play, /pause, /skip, /nowplaying, /status, /setdirs, /upload")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
