"""The change workflow: before config -> apply -> verify -> after config."""

from contextlib import nullcontext
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from automation import report
from automation.netconf_ops import (
    NetconfError, edit_config, get_running_config, supports_candidate, verify_change,
)


@dataclass
class ChangeResult:
    change: object
    applied: bool = False
    verified: bool = False
    missing: list = field(default_factory=list)
    section_xml: str = ""


@dataclass
class WorkflowResult:
    host: str
    started: datetime
    changes: list = field(default_factory=list)
    before_xml: str = ""
    after_xml: str = ""
    diff: str = ""
    before_path: Path = None
    after_path: Path = None
    diff_path: Path = None
    error: str = ""

    @property
    def success(self) -> bool:
        return not self.error and bool(self.changes) and all(c.verified for c in self.changes)


def run_workflow(session, changes, host, output_dir=report.OUTPUT_DIR, log=print) -> WorkflowResult:
    result = WorkflowResult(host=host, started=datetime.now())
    result.changes = [ChangeResult(change=c) for c in changes]
    stamp = report.timestamp()

    # 1. Running-config before
    log("[1/4] Reading running-config BEFORE changes...")
    result.before_xml = get_running_config(session)
    result.before_path = report.save_text(result.before_xml, f"{stamp}_running_before.xml", output_dir)
    log(f"      saved to {result.before_path}")

    # 2. Apply the changes. With a candidate datastore all three are committed
    #    together, or none are; otherwise each one goes straight to running.
    use_candidate = supports_candidate(session)
    target = "candidate" if use_candidate else "running"
    log(f"[2/4] Applying {len(changes)} changes (target datastore: {target})...")
    lock = session.locked("candidate") if use_candidate else nullcontext()
    try:
        with lock:
            for item in result.changes:
                log(f"      - {item.change.title} [{item.change.yang_model}]")
                edit_config(session, item.change.config_xml, target)
                item.applied = True
            if use_candidate:
                session.commit()
    except NetconfError as exc:
        result.error = f"{item.change.title}: {exc}"
        log(f"      ERROR: {result.error}")
        if use_candidate:
            for done in result.changes:
                done.applied = False
            try:
                session.discard_changes()
                log("      Candidate changes discarded; running-config untouched.")
            except Exception:
                log("      WARNING: could not discard candidate changes.")
    except Exception as exc:  # e.g. lock or commit refused by the device
        result.error = f"{type(exc).__name__}: {exc}"
        log(f"      ERROR: {result.error}")
        if use_candidate:
            for done in result.changes:
                done.applied = False

    # 3. Verify each applied change by reading it back
    log("[3/4] Verifying changes...")
    for item in result.changes:
        if not item.applied:
            log(f"      - {item.change.title}: skipped (not applied)")
            continue
        try:
            item.verified, item.missing, item.section_xml = verify_change(
                session, item.change.filter_xml, item.change.expected)
        except NetconfError as exc:
            item.missing = [str(exc)]
        status = "OK" if item.verified else f"FAILED (missing: {', '.join(item.missing)})"
        log(f"      - {item.change.title}: {status}")

    # 4. Running-config after, plus the diff
    log("[4/4] Reading running-config AFTER changes...")
    result.after_xml = get_running_config(session)
    result.after_path = report.save_text(result.after_xml, f"{stamp}_running_after.xml", output_dir)
    result.diff = report.make_diff(result.before_xml, result.after_xml)
    result.diff_path = report.save_text(result.diff or "(no differences)\n", f"{stamp}_diff.txt", output_dir)
    log(f"      saved to {result.after_path}")
    log(f"      diff saved to {result.diff_path}")
    return result
