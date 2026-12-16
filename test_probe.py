import io
import json
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError, URLError

from realer_probe import MAX_RESPONSE, NoRedirect, ProbeError, request_bootstrap, summarize

ID = "cdv_example"


def fixture():
    return {
        "code": 2000,
        "device": {"id": ID, "supported_model_api_version": True},
        "runtime": {"available_protocols": ["https"]},
        "catalog": {"commands": [{"id": "cmd_example"}], "sensors": [{"error": {}}]},
    }


class Response(io.BytesIO):
    status = 200


class ProbeTests(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(summarize(fixture(), ID), {
            "protocols": ["https"], "commands": 1, "commands_with_errors": 0,
            "sensors": 1, "sensors_with_errors": 1,
        })

    def test_wrong_device(self):
        with self.assertRaises(ProbeError):
            summarize(fixture(), "cdv_other")

    def test_application_error(self):
        data = fixture()
        data["code"] = 4001
        with self.assertRaises(ProbeError):
            summarize(data, ID)

    def test_unsupported_version(self):
        data = fixture()
        data["device"]["supported_model_api_version"] = False
        with self.assertRaises(ProbeError):
            summarize(data, ID)

    def test_bad_catalog(self):
        data = fixture()
        data["catalog"]["commands"] = [42]
        with self.assertRaises(ProbeError):
            summarize(data, ID)

    def test_mqtt(self):
        data = fixture()
        data["runtime"]["available_protocols"] = ["mqtt"]
        self.assertEqual(summarize(data, ID)["protocols"], ["mqtt"])

    def test_unknown_protocol(self):
        data = fixture()
        data["runtime"]["available_protocols"] = ["http"]
        with self.assertRaises(ProbeError):
            summarize(data, ID)

    def test_request(self):
        opener = Mock()
        opener.open.return_value = Response(json.dumps(fixture()).encode())
        self.assertEqual(request_bootstrap(ID, "fake-token", opener=opener)["commands"], 1)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.full_url, f"https://api.therealer.com/iot/v1/devices/{ID}/bootstrap")
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(request.get_header("Authorization"), "Bearer fake-token")
        self.assertEqual(opener.open.call_args.kwargs["timeout"], 10)

    def test_bad_inputs_never_contact_network(self):
        opener = Mock()
        for device, token in [("../other", "ok"), (ID, None), (ID, "x\r\nAuthorization: evil")]:
            with self.subTest(device=device), self.assertRaises(ProbeError):
                request_bootstrap(device, token, opener=opener)
        opener.open.assert_not_called()

    def test_refuse_redirect(self):
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, "", {}, "https://other.invalid"))

    def test_http_failure_does_not_leak_token(self):
        opener = Mock()
        opener.open.side_effect = HTTPError("https://example.invalid", 401, "fake-token", {}, None)
        with self.assertRaisesRegex(ProbeError, "^HTTP error: 401$"):
            request_bootstrap(ID, "fake-token", opener=opener)

    def test_network_failure(self):
        opener = Mock()
        opener.open.side_effect = URLError("private details")
        with self.assertRaisesRegex(ProbeError, "^Network or TLS failure.$"):
            request_bootstrap(ID, "fake-token", opener=opener)

    def test_response_too_large(self):
        opener = Mock()
        opener.open.return_value = Response(b" " * (MAX_RESPONSE + 1))
        with self.assertRaisesRegex(ProbeError, "size limit"):
            request_bootstrap(ID, "fake-token", opener=opener)

    def test_invalid_json(self):
        opener = Mock()
        opener.open.return_value = Response(b"{")
        with self.assertRaisesRegex(ProbeError, "Invalid JSON"):
            request_bootstrap(ID, "fake-token", opener=opener)


if __name__ == "__main__":
    unittest.main()
