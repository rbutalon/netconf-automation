"""Saves configs and diffs, and builds the notification message."""

import difflib
from datetime import datetime
from pathlib import Path

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs"


def timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def save_text(text: str, filename: str, output_dir: Path = OUTPUT_DIR) -> Path:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / filename
    path.write_text(text, encoding="utf-8")
    return path


def make_diff(before: str, after: str) -> str:
    lines = difflib.unified_diff(
        before.splitlines(keepends=True),
        after.splitlines(keepends=True),
        fromfile="running-config (before)",
        tofile="running-config (after)",
    )
    return "".join(lines)


def build_message(result) -> str:
    """Markdown message for the WebEx SE Teams room."""
    status = "SUCCESS" if result.success else "FAILED"
    lines = [
        f"**Network change {status}** on `{result.host}`",
        f"Time: {result.started:%Y-%m-%d %H:%M:%S}",
        "",
    ]
    for item in result.changes:
        if item.verified:
            mark = "verified"
        elif item.applied:
            mark = "NOT verified"
        else:
            mark = "not applied"
        lines.append(f"- {item.change.title} ({mark}): {item.change.summary}")
    if result.error:
        lines += ["", f"Error: {result.error}"]
    lines += ["", "Sent automatically by the L1 NETCONF automation tool."]
    return "\n".join(lines)
