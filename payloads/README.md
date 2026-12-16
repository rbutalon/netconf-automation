# IOS XE lab handoff

Each edit has a matching `filter_*.xml` subtree for the verification read.
`automation/changes.py` escapes and inserts the values. The NETCONF client
adds the filter wrapper.

| Edit | Target | What to check on readback |
| --- | --- | --- |
| `interface_description.xml` | Existing interface by name | Description matches the request |
| `loopback.xml` | New software loopback | Name, IPv4 address and dotted netmask |
| `banner.xml` | Native MOTD banner | Message text |

## Preview without a router

From the repository root with the project dependencies installed, run
`python main.py --dry-run --yes`. Expect three edits and three filters.
This preview does not need credentials or contact Webex.

## Prepare a writable lab

1. Use a reserved IOS XE lab or the team's CSR1000v. On a self-managed
   router with SSH and an authorized account, enable NETCONF if needed
   with `configure terminal`, `netconf-yang`, then `end`. For a hosted lab,
   use its supplied connection details and access instructions.
2. Copy `.env.example` to `.env` if it does not already exist. Set
   `NETCONF_HOST`, `NETCONF_PORT` (default 830), `NETCONF_USERNAME` and
   `NETCONF_PASSWORD` locally. Keep credentials out of Git.
3. Check that the device supports `ietf-interfaces`, `ietf-ip` with dotted
   netmasks and `Cisco-IOS-XE-native`. Choose an existing non-management
   interface and an unused loopback number and IPv4 address. Record the
   original description and MOTD so they can be restored.
4. For the live test, run `python main.py` interactively. Review the values
   before confirming. This writes to the router and attempts a Webex
   notification. Compare the three readbacks and the diff in `outputs/`
   with the request. Check the mask manually because the app verifies
   only the loopback name and IP. Restore the lab settings after the demo.
