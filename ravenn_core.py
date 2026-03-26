import asyncio
import json
import os
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

USER_CONFIG_FILE = "user_config.json"


@dataclass
class CoreCommandResult:
    ok: bool
    text: str
    exit_code: int = 0
    stderr: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


def resolve_executable(env_var_name: str, known_paths: list[str], path_candidates: list[str]) -> str:
    env_value = os.getenv(env_var_name, "").strip()
    if env_value:
        env_value = os.path.abspath(os.path.normpath(env_value.strip('"')))
        if os.path.exists(env_value):
            return env_value
        raise RuntimeError(
            f"{env_var_name} is set but does not exist: {env_value}. Update .env with a valid path."
        )

    for path in known_paths:
        if os.path.exists(path):
            return path

    for candidate in path_candidates:
        found = shutil.which(candidate)
        if found:
            return found

    raise RuntimeError(
        f"Could not resolve executable for {env_var_name}. "
        f"Set {env_var_name} in .env or install one of: {', '.join(path_candidates)}"
    )


def resolve_claude_invocation() -> list[str]:
    env_value = os.getenv("CLAUDE_PATH", "").strip()
    if env_value:
        env_value = os.path.abspath(os.path.normpath(env_value.strip('"')))
        if not os.path.exists(env_value):
            raise RuntimeError(
                f"CLAUDE_PATH is set but does not exist: {env_value}. Update .env with a valid path."
            )
        if env_value.lower().endswith(".js"):
            return ["node", env_value]
        return [env_value]

    known_js_path = (
        r"C:\Users\vikas\AppData\Roaming\npm\node_modules\@anthropic-ai\claude-code\cli.js"
    )
    if os.path.exists(known_js_path):
        return ["node", known_js_path]

    claude_exec = shutil.which("claude") or shutil.which("claude.cmd")
    if claude_exec:
        return [claude_exec]

    raise RuntimeError(
        "Could not resolve Claude CLI. Set CLAUDE_PATH in .env to either "
        "the claude executable path or Claude cli.js path."
    )


def get_gemini_path() -> str:
    return resolve_executable(
        env_var_name="GEMINI_PATH",
        known_paths=[
            r"C:\Users\vikas\AppData\Roaming\npm\gemini.cmd",
            r"C:\Program Files\nodejs\gemini.cmd",
        ],
        path_candidates=["gemini", "gemini.cmd"],
    )


def build_gemini_exec_args(prompt: str, include_dirs: str, yolo: bool) -> list[str]:
    gemini_path = get_gemini_path()
    args = [gemini_path, "-p", prompt, "--output-format", "stream-json"]

    if include_dirs:
        args.extend(["--include-directories", include_dirs])

    args.extend(["--approval-mode", "yolo" if yolo else "plan"])

    if gemini_path.lower().endswith((".cmd", ".bat")):
        return ["cmd", "/c", *args]
    return args


def _config_file_path() -> Path:
    return Path(USER_CONFIG_FILE)


def load_user_configs() -> dict[str, Any]:
    config_path = _config_file_path()
    if not config_path.exists():
        return {}

    try:
        with config_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def save_user_config(user_id: int, config: dict[str, Any]) -> None:
    configs = load_user_configs()
    configs[str(user_id)] = config
    with _config_file_path().open("w", encoding="utf-8") as f:
        json.dump(configs, f, indent=4)


def normalize_path_text(path: str) -> str:
    cleaned = str(path).strip().strip("`").strip('"')
    return os.path.abspath(os.path.normpath(cleaned))


def normalize_allowed_dirs_string(raw: str) -> str:
    raw = str(raw or "").strip()
    if not raw:
        return ""

    normalized: list[str] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        normalized.append(normalize_path_text(part))
    return ",".join(normalized)


def normalize_user_config(config: dict[str, Any]) -> Optional[dict[str, Any]]:
    if not isinstance(config, dict):
        return None

    nickname = str(config.get("nickname", "User")).strip() or "User"
    project_path_raw = config.get("project_path")
    if not project_path_raw:
        return None

    project_path = normalize_path_text(str(project_path_raw))
    allowed_dirs = normalize_allowed_dirs_string(str(config.get("allowed_dirs", "")))

    normalized = dict(config)
    normalized["nickname"] = nickname
    normalized["project_path"] = project_path
    normalized["allowed_dirs"] = allowed_dirs
    return normalized


def get_user_config(user_id: int) -> Optional[dict[str, Any]]:
    configs = load_user_configs()
    raw_config = configs.get(str(user_id))
    return normalize_user_config(raw_config) if raw_config else None


def is_safe_path(path: str) -> tuple[bool, str]:
    path = normalize_path_text(path).lower()

    drive = os.path.splitdrive(path)[0]
    if path == drive + os.path.sep or path == drive + "/":
        return (
            False,
            "You cannot set a root drive as your project path. Please provide a specific subfolder.",
        )

    restricted = [
        r"c:\windows",
        r"c:\users",
        r"c:\program files",
        r"c:\program files (x86)",
        r"c:\users\public",
    ]
    for restricted_path in restricted:
        if path.startswith(restricted_path):
            return (
                False,
                f"The directory `{restricted_path}` is restricted for security reasons. "
                "Please use a personal project folder.",
            )

    return True, ""


def validate_directory(path: str) -> tuple[Optional[str], Optional[str]]:
    normalized = normalize_path_text(path)
    if not os.path.isdir(normalized):
        return None, f"`{normalized}` is not a valid directory."

    safe, error_msg = is_safe_path(normalized)
    if not safe:
        return None, error_msg

    return normalized, None


def parse_and_validate_allowed_dirs(raw_input: str) -> tuple[Optional[str], Optional[str]]:
    raw_input = str(raw_input or "").strip()
    if not raw_input or raw_input.lower() == "none":
        return "", None

    normalized_dirs: list[str] = []
    for path in raw_input.split(","):
        path = path.strip()
        if not path:
            continue

        normalized, error = validate_directory(path)
        if error:
            return None, error
        normalized_dirs.append(normalized)

    return ",".join(normalized_dirs), None


def is_authorized_user(user_id: int, allowed_user_id: int) -> bool:
    if allowed_user_id == 0:
        return False
    return user_id == allowed_user_id


def clean_ansi(text: str) -> str:
    ansi_escape = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")
    return ansi_escape.sub("", text)


def filter_cli_stderr(stderr_output: str) -> str:
    ignore_patterns = [
        "Loaded cached credentials",
        "Reading config",
        "Checking for updates",
    ]
    return "\n".join(
        line for line in stderr_output.splitlines() if not any(p in line for p in ignore_patterns)
    ).strip()


def format_markdownv2_codeblock(text: str) -> str:
    # Keep codeblock output readable; only neutralize fence collisions.
    cleaned = clean_ansi(text or "").replace("```", "'''")
    return f"```\n{cleaned}\n```"


def split_text_chunks(text: str, chunk_size: int = 3500) -> list[str]:
    source = text or ""
    if len(source) <= chunk_size:
        return [source]

    chunks: list[str] = []
    start = 0
    while start < len(source):
        end = min(start + chunk_size, len(source))
        if end < len(source):
            newline = source.rfind("\n", start, end)
            if newline > start:
                end = newline
        chunks.append(source[start:end].strip())
        start = end
    return [c for c in chunks if c]


async def run_gemini(
    prompt: str,
    user_id: int,
    yolo: bool,
    env: Optional[dict[str, str]],
    allowed_user_id: int,
) -> CoreCommandResult:
    if not is_authorized_user(user_id, allowed_user_id):
        return CoreCommandResult(False, "You are not authorized to use this Ravenn instance.", metadata={"reason": "unauthorized"})

    config = get_user_config(user_id)
    if not config:
        return CoreCommandResult(False, "You have not set up your profile yet. Use /setup to get started.", metadata={"reason": "missing_config"})

    include_dirs = config.get("allowed_dirs", "").strip()
    cwd = config.get("project_path", os.getcwd())
    session_name = f"user_{user_id}"

    if not os.path.isdir(cwd):
        return CoreCommandResult(
            False,
            f"Your configured project path no longer exists: {cwd}. Please run /setup again.",
            metadata={"reason": "invalid_cwd", "cwd": cwd},
        )

    try:
        process = await asyncio.create_subprocess_exec(
            *build_gemini_exec_args(prompt, include_dirs, yolo),
            cwd=cwd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env or os.environ.copy(),
        )
    except Exception as exc:
        return CoreCommandResult(False, f"Error starting Gemini CLI: {exc}", metadata={"reason": "spawn_error"})

    full_response = ""
    last_tool = None

    assert process.stdout is not None
    async for line in process.stdout:
        if not line:
            break

        line_text = line.decode(errors="replace").strip()
        if not line_text:
            continue

        if not (line_text.startswith("{") and line_text.endswith("}")):
            continue

        try:
            event = json.loads(line_text)
        except json.JSONDecodeError:
            continue

        if event.get("type") == "message" and event.get("role") == "assistant":
            full_response += str(event.get("content", ""))
        elif event.get("type") == "tool_use":
            last_tool = event.get("tool_name", "unknown")

    stderr_bytes = await process.stderr.read() if process.stderr else b""
    await process.wait()
    exit_code = process.returncode

    full_response = clean_ansi(full_response).strip()
    filtered_stderr = filter_cli_stderr(stderr_bytes.decode(errors="replace").strip())

    if not full_response:
        if filtered_stderr:
            final_output = f"Gemini CLI Error (exit code {exit_code}):\n{filtered_stderr}"
            return CoreCommandResult(False, final_output, exit_code, filtered_stderr)
        if exit_code and exit_code != 0:
            return CoreCommandResult(False, f"Gemini CLI exited with code {exit_code} and no output.", exit_code)
        if last_tool:
            return CoreCommandResult(True, f"Action completed using tool: {last_tool}", exit_code, filtered_stderr, {"tool": last_tool})
        return CoreCommandResult(True, f"Done. ({session_name})", exit_code, filtered_stderr)

    suffix = f"\n\n[stderr]\n{filtered_stderr}" if filtered_stderr else ""
    final_output = full_response + suffix
    return CoreCommandResult(True, final_output, exit_code, filtered_stderr, {"session": session_name})


async def run_claude(prompt: str, env: Optional[dict[str, str]], full_access: bool) -> CoreCommandResult:
    try:
        invocation = resolve_claude_invocation()
    except RuntimeError as exc:
        return CoreCommandResult(False, str(exc), metadata={"reason": "resolve_error"})

    cmd = [*invocation, "-p", prompt]
    if full_access:
        cmd.extend(["--dangerously-skip-permissions", "--add-dir", "C:\\", "D:\\"])

    try:
        process = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env or os.environ.copy(),
        )
        stdout, stderr = await process.communicate()
    except Exception as exc:
        return CoreCommandResult(False, f"Error running Claude Code: {exc}", metadata={"reason": "spawn_error"})

    exit_code = process.returncode
    output = clean_ansi(stdout.decode(errors="replace").strip())
    filtered_stderr = clean_ansi(filter_cli_stderr(stderr.decode(errors="replace").strip()))

    if exit_code != 0:
        body = filtered_stderr or output or "No error output."
        return CoreCommandResult(False, f"Claude CLI Error (exit code {exit_code}):\n{body}", exit_code, filtered_stderr)

    final_output = output or filtered_stderr or "Claude returned no output."
    return CoreCommandResult(True, final_output, exit_code, filtered_stderr)


async def run_spotify(command: str, query: Optional[str] = None) -> str:
    spotify_script = Path(__file__).resolve().parent / "spotify_control.py"
    cmd = [sys.executable, str(spotify_script), command]
    if query:
        cmd.append(query)

    process = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await process.communicate()
    output = stdout.decode(errors="replace").strip()
    err = stderr.decode(errors="replace").strip()

    if process.returncode != 0:
        return f"Spotify command failed (exit code {process.returncode}): {err or output or 'Unknown error'}"
    return output or err or "Command executed."
