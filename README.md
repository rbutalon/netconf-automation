# DEVASC NETCONF Automation

A console tool that lets **L1 Support Engineers** apply common router changes
without CLI access. It uses **NETCONF** and **YANG** models on a Cisco IOS XE
router, verifies every change, and notifies the **WebEx** SE Teams room.

## What it does

1. Read the running-config **before** changes (saved to `outputs/`)
2. Apply **three changes** via NETCONF `edit-config`
   - Change an interface description (`ietf-interfaces`)
   - Create a loopback interface with an IP (`ietf-interfaces` + `ietf-ip`)
   - Set the MOTD login banner (`Cisco-IOS-XE-native`)
3. Verify each change by reading it back
4. Read the running-config **after** changes and produce a diff
5. Send a notification to the WebEx SE Teams room

## Team and ownership

| Member  | Role                          | Owns |
|---------|-------------------------------|------|
| Rob     | Python automation lead        | `main.py`, `automation/`, `tests/` |
| JP      | Network / YANG engineer       | `payloads/` (XML templates + filters), lab setup |
| Jana    | WebEx integration and DevOps  | `notifications/`, WebEx deps in `requirements.txt`, README polish, end-to-end testing |
| Daemiel | Documentation and presentation| `docs/` (rubric answers, slides, reflection) |

Everyone commits their own part on their own branch and opens a pull request.

## Project layout

```
devasc-netconf-automation/
├── main.py                  # Entry point: L1 console app            (Rob)
├── automation/
│   ├── config.py            # Loads router settings from .env         (Rob)
│   ├── changes.py           # Builds the 3 changes from payloads/     (Rob)
│   ├── netconf_ops.py       # NETCONF get/edit/verify helpers         (Rob)
│   ├── workflow.py          # Before -> change -> verify -> after     (Rob)
│   └── report.py            # Saves configs, diff, notification text  (Rob)
├── payloads/                # YANG-based XML templates and filters    (JP)
├── notifications/           # WebEx notification module               (Jana)
├── docs/                    # Deliverables and presentation material  (Daemiel)
├── outputs/                 # Generated configs and diffs (git-ignored)
├── tests/                   # Unit tests with a fake NETCONF device   (Rob)
├── .env.example             # Copy to .env and fill in
└── requirements.txt
```

## Contracts between the parts

These are the agreed interfaces so everyone can work in parallel.

### `payloads/` (JP)

`automation/changes.py` loads these files and fills `$placeholders` using
Python's `string.Template`. Values are XML-escaped before they are inserted.

| File | Root element | Placeholders |
|------|--------------|--------------|
| `interface_description.xml`        | `<config>` | `$interface_name`, `$description` |
| `filter_interface_description.xml` | subtree filter (one root element, no `<filter>` wrapper) | `$interface_name` |
| `loopback.xml`                     | `<config>` | `$loopback_name`, `$loopback_ip`, `$loopback_netmask` |
| `filter_loopback.xml`              | subtree filter | `$loopback_name` |
| `banner.xml`                       | `<config>` | `$banner_text` |
| `filter_banner.xml`                | subtree filter | none |

- Edit payloads must have `<config>` as the root element
  (`xmlns="urn:ietf:params:xml:ns:netconf:base:1.0"`).
- `$loopback_name` is the full name, e.g. `Loopback100`.
- Check that your templates render with: `python main.py --dry-run`

### `notifications/` (Jana)

`main.py` imports this function if the module exists:

```python
# notifications/webex_notify.py
def send_notification(message: str) -> bool:
    """Post `message` (Markdown) to the WebEx room. Return True on success."""
```

- Read `WEBEX_TOKEN` and `WEBEX_ROOM_ID` from the environment (`.env`).
- Add `notifications/__init__.py` so it is a package.
- Until this module exists, `main.py` prints the message instead of sending it.

### `docs/` (Daemiel)

Rubric answers, team roles and strategy, presentation slides and the team
reflection. Screenshots and sample output can be taken from `outputs/`.

## Setup

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # then fill in the router and WebEx values
```

The router needs NETCONF enabled (`netconf-yang`). You can use the Cisco
DevNet IOS XE always-on sandbox or the CSR1000v in the DEVASC VM.

## Usage

Interactive (prompts for each value):

```bash
python main.py
```

Non-interactive (good for the demo recording):

```bash
python main.py --interface GigabitEthernet2 --description "Customer A uplink" ^
  --loopback 100 --loopback-ip 10.100.100.1 --loopback-mask 255.255.255.255 ^
  --banner "Authorized access only" --yes
```

Other options:

- `--dry-run` renders the three payloads and prints them without connecting
- `--print-config` also prints the full running-config before and after

Run the tests:

```bash
python -m unittest discover -s tests -v
```

## Git workflow

1. `git checkout main && git pull`
2. `git checkout -b <area>/<short-name>` (e.g. `payloads/yang-templates`,
   `webex/notify-module`, `docs/rubric-answers`)
3. Commit only the files you own, then `git push -u origin <branch>`
4. Open a pull request into `main` and ask one teammate to review it
5. Never commit `.env` or real tokens or passwords


## WebEx Notification Integration

The application integrates with the Cisco WebEx Messaging API to notify L1 and L2 Support Engineers after network configuration updates.

### Features

- Sends Markdown notifications to a designated WebEx room.
- Uses a WebEx Bot access token for authentication.
- Retrieves credentials from environment variables.
- Handles API and connection errors.
- Returns True when a notification is successfully sent and False when an error occurs.

### Configuration

Create a local `.env` file using `.env.example` as a reference.

Add the following WebEx credentials:

```env
WEBEX_TOKEN=your_bot_token
WEBEX_ROOM_ID=your_room_id
```

Do not commit the `.env` file or expose your bot token.

### Notification Module

The notification module is located at:

`notifications/webex_notify.py`

Main function:

`send_notification(message: str) -> bool`

### Dependencies

The WebEx integration uses:

- `requests` for HTTP communication with the WebEx API.
- `python-dotenv` for loading environment variables.

### Testing

The notification module must be tested using valid WebEx bot credentials and a WebEx room ID before being integrated into the complete NETCONF automation workflow.

