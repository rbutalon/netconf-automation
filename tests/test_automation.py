"""Unit tests for the automation package, using a fake NETCONF device."""

import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from lxml import etree
from ncclient.operations import RPCError

import main
from automation import report
from automation.changes import (
    ChangeRequest, PayloadMissingError, build_changes, render_template,
)
from automation.workflow import run_workflow

FIXTURES = Path(__file__).parent / "fixtures" / "payloads"
NC_NS = "urn:ietf:params:xml:ns:netconf:base:1.0"


def make_request(**overrides):
    values = dict(
        interface_name="GigabitEthernet2",
        description="Customer A uplink",
        loopback_number=100,
        loopback_ip="10.100.100.1",
        loopback_netmask="255.255.255.255",
        banner_text="Authorized access only",
    )
    values.update(overrides)
    return ChangeRequest(**values)


def make_rpc_error(message):
    xml = (f'<rpc-error xmlns="{NC_NS}"><error-type>application</error-type>'
           f'<error-tag>invalid-value</error-tag><error-severity>error</error-severity>'
           f'<error-message>{message}</error-message></rpc-error>')
    return RPCError(etree.fromstring(xml))


class FakeSession:
    """Keeps applied <config> children in memory and returns them on get-config."""

    def __init__(self, candidate=False, fail_on_call=None):
        self.server_capabilities = (
            ["urn:ietf:params:netconf:capability:candidate:1.0"] if candidate else [])
        self.running, self.pending = [], []
        self.candidate = candidate
        self.fail_on_call = fail_on_call
        self.edit_calls = 0
        self.committed = self.discarded = False

    def get_config(self, source, filter=None):
        body = "".join(self.running)
        return SimpleNamespace(data_xml=f'<data xmlns="{NC_NS}"><base>startup</base>{body}</data>')

    def edit_config(self, target, config):
        self.edit_calls += 1
        if self.edit_calls == self.fail_on_call:
            raise make_rpc_error("simulated device rejection")
        root = etree.fromstring(config.encode())
        children = [etree.tostring(c, encoding="unicode") for c in root]
        (self.pending if target == "candidate" else self.running).extend(children)
        return SimpleNamespace(ok=True, error=None)

    @contextmanager
    def locked(self, target):
        yield

    def commit(self):
        self.running.extend(self.pending)
        self.pending = []
        self.committed = True

    def discard_changes(self):
        self.pending = []
        self.discarded = True


class ChangeRequestTests(unittest.TestCase):
    def test_valid_request_passes(self):
        make_request().validate()

    def test_bad_ip_rejected(self):
        with self.assertRaisesRegex(ValueError, "IPv4 address"):
            make_request(loopback_ip="10.0.0.999").validate()

    def test_bad_mask_rejected(self):
        with self.assertRaisesRegex(ValueError, "subnet mask"):
            make_request(loopback_netmask="255.0.255.0").validate()

    def test_empty_description_rejected(self):
        with self.assertRaisesRegex(ValueError, "Description"):
            make_request(description="  ").validate()


class TemplateTests(unittest.TestCase):
    def test_values_are_xml_escaped(self):
        xml = render_template("interface_description.xml",
                              {"interface_name": "Gi2", "description": "A & B <test>"}, FIXTURES)
        self.assertIn("A &amp; B &lt;test&gt;", xml)
        etree.fromstring(xml.encode())  # still valid XML

    def test_missing_payload_has_helpful_error(self):
        with tempfile.TemporaryDirectory() as empty:
            with self.assertRaisesRegex(PayloadMissingError, "payloads/"):
                build_changes(make_request(), Path(empty))

    def test_unknown_placeholder_reported(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "x.xml").write_text("<config>$nope</config>")
            with self.assertRaisesRegex(ValueError, r"\$nope"):
                render_template("x.xml", {}, Path(d))

    def test_three_changes_built(self):
        changes = build_changes(make_request(), FIXTURES)
        self.assertEqual([c.key for c in changes], ["interface_description", "loopback", "banner"])


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.changes = build_changes(make_request(), FIXTURES)

    def tearDown(self):
        self.tmp.cleanup()

    def run_with(self, session):
        return run_workflow(session, self.changes, "router1", self.out, log=lambda *_: None)

    def test_running_datastore_success(self):
        result = self.run_with(FakeSession())
        self.assertTrue(result.success)
        self.assertTrue(all(c.verified for c in result.changes))
        self.assertIn("Customer A uplink", result.diff)
        self.assertNotIn("Customer A uplink", result.before_xml)
        for path in (result.before_path, result.after_path, result.diff_path):
            self.assertTrue(path.exists())

    def test_candidate_datastore_commits(self):
        session = FakeSession(candidate=True)
        result = self.run_with(session)
        self.assertTrue(session.committed)
        self.assertTrue(result.success)

    def test_running_failure_stops_and_reports(self):
        result = self.run_with(FakeSession(fail_on_call=2))
        self.assertFalse(result.success)
        self.assertIn("simulated device rejection", result.error)
        self.assertEqual([c.applied for c in result.changes], [True, False, False])
        self.assertTrue(result.changes[0].verified)

    def test_candidate_failure_discards_everything(self):
        session = FakeSession(candidate=True, fail_on_call=3)
        result = self.run_with(session)
        self.assertTrue(session.discarded)
        self.assertFalse(session.committed)
        self.assertFalse(any(c.applied for c in result.changes))
        self.assertEqual(result.diff, "")

    def test_message_lists_each_change(self):
        result = self.run_with(FakeSession(fail_on_call=3))
        message = report.build_message(result)
        self.assertIn("FAILED", message)
        self.assertIn("Interface description (verified)", message)
        self.assertIn("MOTD banner (not applied)", message)


class MainTests(unittest.TestCase):
    def test_dry_run_renders_without_connecting(self):
        with mock.patch.object(main, "build_changes", lambda req: build_changes(req, FIXTURES)), \
             mock.patch.object(main, "connect") as connect, \
             mock.patch("builtins.print"):
            code = main.main(["--yes", "--dry-run"])
        self.assertEqual(code, 0)
        connect.assert_not_called()

    def test_missing_payloads_exit_cleanly(self):
        with tempfile.TemporaryDirectory() as empty, \
             mock.patch.object(main, "build_changes", lambda req: build_changes(req, Path(empty))), \
             mock.patch("builtins.print"):
            self.assertEqual(main.main(["--yes", "--dry-run"]), 2)

    def test_notifier_absent_until_module_added(self):
        with mock.patch.dict("sys.modules", {"notifications": None}):
            self.assertIsNone(main.load_notifier())


if __name__ == "__main__":
    unittest.main()
