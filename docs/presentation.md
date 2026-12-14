# Presentation Slide Deck — DEVASC NETCONF Automation

> Export or copy these slides into PowerPoint (`docs/presentation.pptx`) or Google Slides, and attach your live screenshots from `docs/screenshots/`.

---

## Slide 1: Title & Team
- **Title:** DEVASC NETCONF Automation — Safe L1 Router Changes Without CLI
- **Team & Roles:**
  - **Rob** — Python Automation Lead (`main.py`, `automation/`, `tests/`)
  - **JP** — Network / YANG Engineer (`payloads/`, lab setup)
  - **Jana** — WebEx Integration & DevOps (`notifications/`, E2E testing)
  - **Daemiel** — Documentation & Presentation Lead (`docs/`)

---

## Slide 2: Problem & Solution
- **Problem:** L1 Support Engineers need to apply routine router updates (interface descriptions, loopbacks, MOTD banners) without direct CLI access or risk of manual config errors.
- **Solution:** A Python console app (`main.py`) that:
  1. Validates inputs locally
  2. Captures `running-config` **before** changes
  3. Applies 3 changes via **NETCONF `edit-config`**
  4. Verifies each change via filtered `get-config`
  5. Saves `running-config` **after** + unified diff to `outputs/`
  6. Notifies the **WebEx SE Teams** room

---

## Slide 3: Code Walkthrough
- `main.py` — Parses CLI flags (`--yes`, `--dry-run`, `--print-config`) or prompts interactively; orchestrates the run and notification.
- `automation/config.py` — Loads `NETCONF_HOST`, `NETCONF_PORT`, `NETCONF_USERNAME`, `NETCONF_PASSWORD` from `.env` (`DeviceSettings` masks passwords).
- `automation/changes.py` — `ChangeRequest.validate()` checks IPv4/mask/lengths; `render_template()` XML-escapes values into `payloads/*.xml`.
- `automation/netconf_ops.py` — `ncclient` session wrapper (`iosxe`), `get_running_config()`, `edit_config()`, `verify_change()`.
- `automation/workflow.py` — 4-step pipeline; uses `candidate` datastore (`locked` + `commit` / `discard_changes`) when supported, else `running`.
- `automation/report.py` — Writes timestamped XML/diff files and builds the WebEx Markdown message.

---

## Slide 4: YANG Models & Payloads
| Change | YANG Model(s) | Template & Filter |
|---|---|---|
| Interface description | `ietf-interfaces` | `interface_description.xml` / `filter_interface_description.xml` |
| Loopback interface + IP | `ietf-interfaces` + `ietf-ip` | `loopback.xml` / `filter_loopback.xml` |
| MOTD login banner | `Cisco-IOS-XE-native` | `banner.xml` / `filter_banner.xml` |

- Demonstrates both **vendor-neutral IETF** models and **Cisco IOS XE native** models.

---

## Slide 5: Before / After Configs & Diff
- Show side-by-side / screenshot of:
  - `outputs/<timestamp>_running_before.xml`
  - `outputs/<timestamp>_running_after.xml`
  - `outputs/<timestamp>_diff.txt`
- *(Sample files available in `docs/screenshots/`)*

---

## Slide 6: WebEx SE Teams Notification
- `main.py` calls `notifications.webex_notify.send_notification(message)` using `WEBEX_TOKEN` and `WEBEX_ROOM_ID`.
- Message includes:
  - Overall status (`SUCCESS` / `FAILED`) and target host
  - Timestamp
  - Per-change verification status (`verified`, `NOT verified`, `not applied`)
- *(Insert screenshot from WebEx room; sample text in `docs/screenshots/sample_webex_message.md`)*

---

## Slide 7: Testing & Safety
- **Offline Unit Tests (`tests/test_automation.py`):**
  - `FakeSession` simulates both `running` and `candidate` datastores and RPC rejections.
  - Tests input validation, XML escaping, missing payloads, rollback/discard on failure, and `--dry-run`.
- **Security:** `.env` and `outputs/` are git-ignored; credentials are never logged or committed.

---

## Slide 8: Team Reflection & Takeaways
- **Contract-first development** (`README.md` interfaces) let all 4 members work in parallel on separate branches.
- **NETCONF/YANG** provides structured validation and reliable read-back verification compared to CLI scripting.
- **Next steps:** Automatic rollback on `running`-only devices, CI test runs on PRs, and multi-router inventory support.
