"""Builds the three configuration changes from the XML templates in payloads/."""

import ipaddress
from dataclasses import dataclass, field
from pathlib import Path
from string import Template
from xml.sax.saxutils import escape

PAYLOAD_DIR = Path(__file__).resolve().parent.parent / "payloads"

MAX_DESCRIPTION = 200
MAX_BANNER = 500


class PayloadMissingError(FileNotFoundError):
    """A template file in payloads/ has not been written yet."""


@dataclass
class ChangeRequest:
    """What the L1 engineer asked for."""
    interface_name: str
    description: str
    loopback_number: int
    loopback_ip: str
    loopback_netmask: str
    banner_text: str

    @property
    def loopback_name(self) -> str:
        return f"Loopback{self.loopback_number}"

    def validate(self) -> None:
        """Raise ValueError with a readable message if any input is invalid."""
        if not self.interface_name.strip():
            raise ValueError("Interface name cannot be empty.")
        if not self.description.strip():
            raise ValueError("Description cannot be empty.")
        if len(self.description) > MAX_DESCRIPTION:
            raise ValueError(f"Description is longer than {MAX_DESCRIPTION} characters.")
        if not 0 <= self.loopback_number <= 2147483647:
            raise ValueError("Loopback number must be between 0 and 2147483647.")
        try:
            ipaddress.IPv4Address(self.loopback_ip)
        except ValueError:
            raise ValueError(f"{self.loopback_ip!r} is not a valid IPv4 address.") from None
        try:
            ipaddress.IPv4Network(f"0.0.0.0/{self.loopback_netmask}")
        except ValueError:
            raise ValueError(f"{self.loopback_netmask!r} is not a valid subnet mask.") from None
        if not self.banner_text.strip():
            raise ValueError("Banner text cannot be empty.")
        if len(self.banner_text) > MAX_BANNER:
            raise ValueError(f"Banner is longer than {MAX_BANNER} characters.")


@dataclass
class Change:
    """One NETCONF change plus how to check that it worked."""
    key: str
    title: str
    yang_model: str
    config_xml: str
    filter_xml: str
    expected: list = field(default_factory=list)
    summary: str = ""


def render_template(name: str, params: dict, payload_dir: Path = PAYLOAD_DIR) -> str:
    path = Path(payload_dir) / name
    if not path.exists():
        raise PayloadMissingError(
            f"{path} not found. The payload templates live in payloads/ "
            "(see 'Contracts between the parts' in the README)."
        )
    template = Template(path.read_text(encoding="utf-8"))
    safe_params = {key: escape(str(value)) for key, value in params.items()}
    try:
        return template.substitute(safe_params)
    except KeyError as exc:
        raise ValueError(
            f"{name} uses placeholder ${exc.args[0]}, which the script does not provide."
        ) from None


def build_changes(req: ChangeRequest, payload_dir: Path = PAYLOAD_DIR) -> list:
    """Return the three changes, rendered and ready to send."""
    req.validate()
    params = {
        "interface_name": req.interface_name,
        "description": req.description,
        "loopback_name": req.loopback_name,
        "loopback_ip": req.loopback_ip,
        "loopback_netmask": req.loopback_netmask,
        "banner_text": req.banner_text,
    }

    def render(name):
        return render_template(name, params, payload_dir)

    return [
        Change(
            key="interface_description",
            title="Interface description",
            yang_model="ietf-interfaces",
            config_xml=render("interface_description.xml"),
            filter_xml=render("filter_interface_description.xml"),
            expected=[req.description],
            summary=f"{req.interface_name} description set to \"{req.description}\"",
        ),
        Change(
            key="loopback",
            title="Loopback interface",
            yang_model="ietf-interfaces + ietf-ip",
            config_xml=render("loopback.xml"),
            filter_xml=render("filter_loopback.xml"),
            expected=[req.loopback_name, req.loopback_ip],
            summary=(f"{req.loopback_name} created with "
                     f"{req.loopback_ip} {req.loopback_netmask}"),
        ),
        Change(
            key="banner",
            title="MOTD banner",
            yang_model="Cisco-IOS-XE-native",
            config_xml=render("banner.xml"),
            filter_xml=render("filter_banner.xml"),
            expected=[req.banner_text],
            summary=f"MOTD banner set to \"{req.banner_text}\"",
        ),
    ]
