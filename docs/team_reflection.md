# Team Reflection — DEVASC NETCONF Automation

*Compiled from reflections by Rob (Python Automation Lead), JP (Network / YANG Engineer), Jana (WebEx Integration & DevOps), and Daemiel (Documentation & Presentation Lead).*

---

## 1. What problem did this project solve, and what was the biggest takeaway?
- **Problem solved:** L1 Support Engineers often need to perform routine router changes (interface descriptions, loopback provisioning, MOTD banners) without having direct CLI access or risking manual syntax mistakes. Our tool wraps those three changes in a guided Python CLI (`main.py`) backed by NETCONF/YANG, automatic verification, config diffing, and WebEx notifications.
- **Key takeaway:** Using model-driven programmability (NETCONF + YANG) instead of screen-scraping CLI output makes network changes structured, repeatable, and much easier to verify programmatically.

## 2. What was the biggest technical challenge, and how did the team overcome it?
- **Challenge:** Coordinating development when the Python automation, YANG XML payloads, and WebEx integration were built by different members—and testing the workflow without always having a live Cisco IOS XE router available.
- **How we overcame it:** We defined clear **interface contracts** up front in `README.md`:
  - `payloads/` templates use `string.Template` placeholders (`$interface_name`, `$description`, `$loopback_name`, `$loopback_ip`, `$loopback_netmask`, `$banner_text`).
  - `notifications/webex_notify.py` exposes `send_notification(message: str) -> bool`.
  - Rob built `tests/test_automation.py` with an in-memory `FakeSession` and dummy fixtures (`tests/fixtures/payloads/`), plus `--dry-run` in `main.py`, so the core workflow could be verified offline.

## 3. How did the team collaborate and divide responsibilities?
- **Parallel branch workflow:** Each member owned a distinct folder and worked on a dedicated branch before opening a Pull Request into `main`:
  - **Rob:** `main.py`, `automation/`, `tests/`
  - **JP:** `payloads/` and IOS XE lab setup
  - **Jana:** `notifications/`, WebEx dependencies in `requirements.txt`, README polish, E2E testing
  - **Daemiel:** `docs/` (`rubric_answers.md`, `team_reflection.md`, presentation, and screenshots)
- Having clear file ownership prevented merge conflicts and kept PR reviews focused.

## 4. How did you ensure reliability, safety, and security?
- **Input validation & XML escaping:** `ChangeRequest.validate()` in `automation/changes.py` validates IPv4 addresses, subnet masks, loopback ranges, and string lengths before connecting, and `render_template()` XML-escapes all values.
- **Transactional safety:** `run_workflow()` in `automation/workflow.py` checks `supports_candidate(session)`. When supported, it locks the `candidate` datastore, applies all three changes, and commits atomically—or calls `discard_changes()` if any step fails.
- **Read-back verification & audit trail:** Every applied change is verified via a filtered `get-config` (`verify_change()`), and before/after configs plus a unified diff are saved to `outputs/`.
- **Secret management:** Router and WebEx credentials live in `.env` (git-ignored), and `DeviceSettings.__repr__` masks passwords.

## 5. What worked well in our team process?
- Agreeing on the `README.md` contracts early meant nobody was blocked waiting for another teammate's code.
- Designing `main.py` to gracefully fall back to printing the WebEx message when `notifications/webex_notify.py` is not yet present allowed incremental integration.

## 6. What would we improve next time?
- Add support for **rollback snapshots** (restoring `before_xml` automatically if post-change verification fails on a `running`-only device).
- Expand unit tests to cover live-like IOS XE XML namespaces in fixtures and add CI (GitHub Actions) to run `python -m unittest discover -s tests -v` on every Pull Request.
- Support targeting multiple routers from an inventory file (e.g., YAML/CSV) rather than a single `.env` host.
