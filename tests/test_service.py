import json
import logging
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from threading import Thread
from urllib.request import Request, urlopen

from masker import mask
from service import DemoProvider, DocumentStore, MaskedLlmClient, reviewer_handler

SAMPLE = (
    "Client: Jane Smith\nJane Smith invested $12,500.\n"
    "Address: 42 Jane Smith Street\nEmail: jane@example.com\n"
    "SSN: 000-12-3456\nPhone: (415) 555-0100\nAccount: #AC-99120\n"
    "Benchmark: S&P 500"
)
EXPECTED = {
    "[CLIENT_1]": "Jane Smith",
    "[AMOUNT_1]": "$12,500",
    "[ADDRESS_1]": "42 Jane Smith Street",
    "[EMAIL_1]": "jane@example.com",
    "[SSN_1]": "000-12-3456",
    "[PHONE_1]": "(415) 555-0100",
    "[ACCOUNT_1]": "#AC-99120",
}


@contextmanager
def run_server(handler):
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def post(base_url, path, payload):
    request = Request(base_url + path, json.dumps(payload).encode(),
                      {"Content-Type": "application/json"})
    with urlopen(request, timeout=5) as response:
        return json.load(response)


def test_masks_all_types_and_prefers_complete_address():
    document = mask(SAMPLE)
    assert document.token_map == EXPECTED
    assert "Address: [ADDRESS_1]" in document.text
    assert document.text.count("[CLIENT_1]") == 2
    assert document.text.endswith("Benchmark: S&P 500")
    assert mask("Fund minimum: $12,500.").text == "Fund minimum: $12,500."


def test_reviewer_flow_sends_masked_http_bytes_and_logs(tmp_path, caplog):
    requests = {}

    class RecordingProvider(DemoProvider):
        def read_body(self):
            body = super().read_body()
            requests[self.path] = body
            return body

    caplog.set_level(logging.INFO)
    with run_server(RecordingProvider) as provider:
        store = DocumentStore(tmp_path / "test.sqlite3")
        handler = reviewer_handler(MaskedLlmClient(provider), store, dev=True)
        with run_server(handler) as reviewer:
            with urlopen(reviewer, timeout=5) as page:
                assert b"Restore identifiers" in page.read()
            result = post(reviewer, "/analyze", {"text": SAMPLE})
            assert post(reviewer, "/reveal", {"id": result["id"]}) == {"mapping": EXPECTED}

    assert "mapping" not in result
    assert set(requests) == {"/complete", "/embed"}
    for request_bytes in requests.values():
        assert json.loads(request_bytes) == {"input": result["masked"]}
        for token, raw in EXPECTED.items():
            assert raw.encode() not in request_bytes
            assert token.encode() in request_bytes
            assert raw not in caplog.text
    assert "Sent masked complete request" in caplog.text
    assert "Sent masked embed request" in caplog.text
    assert result["payloads"]["completion"] == result["payloads"]["embedding"]
