"""NETCONF helpers: connect, read config, edit config, verify a change."""

from contextlib import contextmanager

from lxml import etree
from ncclient import manager
from ncclient.operations import RPCError
from ncclient.transport.errors import SSHError, AuthenticationError

from automation.config import DeviceSettings


class NetconfError(RuntimeError):
    """A NETCONF operation failed. The message is safe to show to L1."""


@contextmanager
def connect(settings: DeviceSettings):
    """Open a NETCONF session and always close it afterwards."""
    try:
        session = manager.connect(
            host=settings.host,
            port=settings.port,
            username=settings.username,
            password=settings.password,
            hostkey_verify=False,
            look_for_keys=False,
            allow_agent=False,
            timeout=settings.timeout,
            device_params={"name": "iosxe"},
        )
    except AuthenticationError:
        raise NetconfError(f"Login to {settings.host} failed. Check the username and password.") from None
    except (SSHError, OSError) as exc:
        raise NetconfError(f"Cannot reach {settings.host}:{settings.port} ({exc}).") from None

    try:
        yield session
    finally:
        try:
            session.close_session()
        except Exception:
            pass  # the session may already be gone; nothing else to clean up


def pretty_xml(xml_text: str) -> str:
    parser = etree.XMLParser(remove_blank_text=True)
    root = etree.fromstring(xml_text.encode("utf-8"), parser)
    return etree.tostring(root, pretty_print=True, encoding="unicode")


def get_running_config(session, filter_xml: str = None) -> str:
    """Return the running-config (optionally a filtered subtree) as pretty XML."""
    subtree = ("subtree", filter_xml) if filter_xml else None
    try:
        reply = session.get_config(source="running", filter=subtree)
    except RPCError as exc:
        raise NetconfError(f"get-config failed: {exc.message or exc}") from None
    return pretty_xml(reply.data_xml)


def supports_candidate(session) -> bool:
    """True if the router has a candidate datastore (changes can be committed at once)."""
    return any(":candidate" in cap for cap in session.server_capabilities)


def edit_config(session, config_xml: str, target: str = "running") -> None:
    try:
        reply = session.edit_config(target=target, config=config_xml)
    except RPCError as exc:
        raise NetconfError(f"edit-config was rejected: {exc.message or exc}") from None
    if not reply.ok:
        raise NetconfError(f"edit-config was rejected: {reply.error}")


def text_values(xml_text: str) -> list:
    """All non-empty text values in an XML document."""
    root = etree.fromstring(xml_text.encode("utf-8"))
    return [t.strip() for t in root.itertext() if t.strip()]


def verify_change(session, filter_xml: str, expected: list):
    """Read back the changed section and check each expected value is present.

    Returns (ok, missing_values, section_xml).
    """
    section = get_running_config(session, filter_xml)
    values = text_values(section)
    missing = [want for want in expected
               if not any(want == have or want in have for have in values)]
    return (not missing, missing, section)
