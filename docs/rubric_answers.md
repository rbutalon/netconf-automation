# Rubric Answers — DEVASC NETCONF Automation

## 1. Which Changes Were Chosen and Why

The tool automates three common Layer 1 (L1) Support Engineer router tasks on Cisco IOS XE using **NETCONF** (`ncclient`) and **YANG** models, removing the need for direct CLI access:

1. **Interface Description (`ietf-interfaces`)**
   - Updates the description on a target interface (default: `GigabitEthernet2`).
   - **Why:** L1 engineers frequently update interface descriptions during circuit turn-ups or customer handoffs. Automating this prevents typos and enforces a maximum length (`200` characters) and XML escaping.

2. **Loopback Interface with IPv4 Address (`ietf-interfaces` + `ietf-ip`)**
   - Creates a loopback interface (default: `Loopback100`) with an IPv4 address and subnet mask (default: `10.100.100.1` / `255.255.255.255`).
   - **Why:** Loopbacks are standard for management, testing, and routing IDs. Automating creation validates the loopback number (`0`–`2147483647`), IPv4 address, and subnet mask before any NETCONF RPC is sent.

3. **MOTD Login Banner (`Cisco-IOS-XE-native`)**
   - Sets the router's Message of the Day (MOTD) banner (default: `"Authorized access only. All activity is monitored."`).
   - **Why:** Banner updates are a routine compliance/security task, and using `Cisco-IOS-XE-native` demonstrates combining vendor-specific YANG models alongside standard IETF models (`ietf-interfaces`, `ietf-ip`).

### Why This Design Works for L1 Support
- **Before/After Auditing:** Captures `running-config` before and after changes and generates a unified diff in `outputs/`.
- **Transactional Safety:** Uses the `candidate` datastore (`locked`, `commit`, and `discard_changes` on failure) when the router advertises `:candidate` capability, falling back to `running` otherwise.
- **Automated Verification:** Reads back each modified section with a subtree `get-config` filter and checks that expected values are present.
- **Team Visibility:** Posts a Markdown summary (success/failure and per-change status) to the WebEx SE Teams room.

---

## 2. Team Roles and Skills

| Member | Role | Owned Files / Areas | Skills Applied |
|---|---|---|---|
| **Rob** | Python automation lead | `main.py`, `automation/`, `tests/` | Python CLI (`argparse`), `ncclient`, `lxml`, `unittest` with mock/fake NETCONF sessions, clean module architecture |
| **JP** | Network / YANG engineer | `payloads/` (XML templates & subtree filters), lab setup | Cisco IOS XE, NETCONF/YANG (`ietf-interfaces`, `ietf-ip`, `Cisco-IOS-XE-native`), XML subtree filtering |
| **Jana** | WebEx integration & DevOps | `notifications/`, WebEx dependencies in `requirements.txt`, README polish, E2E testing | WebEx REST API / Markdown messaging, Python packaging & environment setup, end-to-end integration testing |
| **Daemiel** | Documentation & presentation lead | `docs/` (`rubric_answers.md`, `team_reflection.md`, `presentation.pptx`, `screenshots/`) | Technical documentation, Git/GitHub collaboration, summarizing architecture and test evidence for presentation |

> **[TODO — Verify with team]:** Adjust the "Skills Applied" column if any teammate wants specific tools/certifications or individual contributions highlighted.

---

## 3. Team Strategy

1. **Contract-First Parallel Development**
   - Before writing all components, the team agreed on explicit interfaces in `README.md`:
     - `payloads/` templates use `string.Template` placeholders (`$interface_name`, `$description`, `$loopback_name`, `$loopback_ip`, `$loopback_netmask`, `$banner_text`) and `<config>` root elements.
     - `notifications/webex_notify.py` exposes `send_notification(message: str) -> bool`.
   - Because of these contracts, `main.py` and `automation/` could be built and tested with `--dry-run` and `tests/fixtures/payloads/` before the real YANG payloads or WebEx module were merged.

2. **Git Branching & Code Review**
   - Each member works on a dedicated feature branch (e.g., `payloads/yang-templates`, `webex/notify-module`, `docs/deliverables`), commits only the files they own, and opens a Pull Request into `main` for peer review.

3. **Safety & Secret Management**
   - Credentials (`NETCONF_*`, `WEBEX_*`) are stored in `.env` (git-ignored) and loaded via `python-dotenv`.
   - `DeviceSettings.__repr__` masks the router password, and `outputs/` is git-ignored so live router configs are not accidentally committed.
