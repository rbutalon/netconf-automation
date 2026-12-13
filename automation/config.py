"""Router connection settings, loaded from environment variables or .env."""

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv is optional; plain env vars still work
    load_dotenv = None


class ConfigError(RuntimeError):
    """Raised when required settings are missing or invalid."""


@dataclass(frozen=True)
class DeviceSettings:
    host: str
    port: int
    username: str
    password: str
    timeout: int = 60

    def __repr__(self) -> str:  # never print the password
        return (f"DeviceSettings(host={self.host!r}, port={self.port}, "
                f"username={self.username!r}, password='***')")


REQUIRED = ("NETCONF_HOST", "NETCONF_USERNAME", "NETCONF_PASSWORD")


def load_device_settings() -> DeviceSettings:
    if load_dotenv is not None:
        load_dotenv()

    missing = [name for name in REQUIRED if not os.getenv(name)]
    if missing:
        raise ConfigError(
            "Missing settings: " + ", ".join(missing)
            + ". Copy .env.example to .env and fill them in."
        )

    port_text = os.getenv("NETCONF_PORT", "830")
    try:
        port = int(port_text)
    except ValueError:
        raise ConfigError(f"NETCONF_PORT must be a number, got {port_text!r}") from None

    return DeviceSettings(
        host=os.environ["NETCONF_HOST"],
        port=port,
        username=os.environ["NETCONF_USERNAME"],
        password=os.environ["NETCONF_PASSWORD"],
    )
