"""L1 Support Engineer console app: apply router changes through NETCONF.

Run `python main.py` for interactive prompts, or `python main.py --help`.
"""

import argparse
import sys

from automation import report
from automation.changes import ChangeRequest, PayloadMissingError, build_changes
from automation.config import ConfigError, load_device_settings
from automation.netconf_ops import NetconfError, connect
from automation.workflow import run_workflow

DEFAULTS = {
    "interface": "GigabitEthernet2",
    "description": "Configured by L1 via NETCONF automation",
    "loopback": 100,
    "loopback_ip": "10.100.100.1",
    "loopback_mask": "255.255.255.255",
    "banner": "Authorized access only. All activity is monitored.",
}


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Apply L1 change requests to a router using NETCONF/YANG.")
    p.add_argument("--interface", help="interface to describe, e.g. GigabitEthernet2")
    p.add_argument("--description", help="new interface description")
    p.add_argument("--loopback", type=int, help="loopback number to create, e.g. 100")
    p.add_argument("--loopback-ip", help="loopback IPv4 address")
    p.add_argument("--loopback-mask", help="loopback subnet mask")
    p.add_argument("--banner", help="MOTD banner text")
    p.add_argument("--yes", action="store_true", help="do not prompt; use given values or defaults")
    p.add_argument("--dry-run", action="store_true", help="render the payloads and exit without connecting")
    p.add_argument("--print-config", action="store_true", help="print the full running-config before and after")
    return p.parse_args(argv)


def ask(label, given, default, interactive):
    """Use the CLI value if given, otherwise prompt (or fall back to the default)."""
    if given is not None:
        return given
    if not interactive:
        return default
    answer = input(f"{label} [{default}]: ").strip()
    return answer or default


def collect_request(args) -> ChangeRequest:
    interactive = not args.yes
    if interactive:
        print("Enter the change request (press Enter to accept the default).\n")
    loopback = ask("Loopback number", args.loopback, DEFAULTS["loopback"], interactive)
    try:
        loopback = int(loopback)
    except ValueError:
        raise ValueError(f"Loopback number must be a whole number, got {loopback!r}.") from None
    return ChangeRequest(
        interface_name=ask("Interface", args.interface, DEFAULTS["interface"], interactive),
        description=ask("New description", args.description, DEFAULTS["description"], interactive),
        loopback_number=loopback,
        loopback_ip=ask("Loopback IP", args.loopback_ip, DEFAULTS["loopback_ip"], interactive),
        loopback_netmask=ask("Loopback mask", args.loopback_mask, DEFAULTS["loopback_mask"], interactive),
        banner_text=ask("MOTD banner", args.banner, DEFAULTS["banner"], interactive),
    )


def load_notifier():
    """Return the WebEx send function, or None if that module is not in the repo yet."""
    try:
        from notifications.webex_notify import send_notification
    except ModuleNotFoundError as exc:
        if exc.name in ("notifications", "notifications.webex_notify"):
            return None
        raise  # the module exists but one of its own imports is missing
    return send_notification


def notify(message: str) -> bool:
    print("\n[Notify] Sending update to the WebEx SE Teams room...")
    send = load_notifier()
    if send is None:
        print("      WebEx module not added yet (notifications/webex_notify.py). Message would be:\n")
        print(message)
        return False
    try:
        sent = bool(send(message))
    except Exception as exc:
        print(f"      WARNING: WebEx notification failed: {exc}")
        return False
    print("      Message sent." if sent else "      WARNING: WebEx did not accept the message.")
    return sent


def print_summary(result, print_config: bool):
    if print_config:
        print("\n========== RUNNING-CONFIG BEFORE ==========")
        print(result.before_xml)
    print("\n========== VERIFIED CHANGES ==========")
    for item in result.changes:
        print(f"\n--- {item.change.title} ({item.change.yang_model}) ---")
        print(item.section_xml.strip() or "(not read back)")
    print("\n========== RUNNING-CONFIG DIFF ==========")
    print(result.diff or "(no differences)")
    if print_config:
        print("\n========== RUNNING-CONFIG AFTER ==========")
        print(result.after_xml)


def main(argv=None) -> int:
    args = parse_args(argv)
    try:
        request = collect_request(args)
        changes = build_changes(request)
    except (ValueError, PayloadMissingError) as exc:
        print(f"Cannot build the change request: {exc}")
        return 2

    print("\nPlanned changes:")
    for c in changes:
        print(f"  - {c.title} [{c.yang_model}]: {c.summary}")

    if args.dry_run:
        for c in changes:
            print(f"\n--- {c.key}: edit-config payload ---\n{c.config_xml.strip()}")
            print(f"--- {c.key}: verification filter ---\n{c.filter_xml.strip()}")
        return 0

    if not args.yes and input("\nApply these changes? [y/N]: ").strip().lower() != "y":
        print("Cancelled. Nothing was changed.")
        return 1

    try:
        settings = load_device_settings()
        print(f"\nConnecting to {settings.host}:{settings.port} over NETCONF...")
        with connect(settings) as session:
            result = run_workflow(session, changes, settings.host)
    except (ConfigError, NetconfError) as exc:
        print(f"\nERROR: {exc}")
        return 1

    print_summary(result, args.print_config)
    notify(report.build_message(result))

    print("\nRESULT:", "all changes applied and verified." if result.success
          else "one or more changes FAILED. Escalate to L2.")
    return 0 if result.success else 1


if __name__ == "__main__":
    sys.exit(main())
