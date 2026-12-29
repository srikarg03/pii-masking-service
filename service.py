"""Local assessment demo for the masking service."""
import argparse
import json
import logging
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sqlite3
import threading
from urllib.request import Request, urlopen
from uuid import uuid4

from masker import mask

ROOT = Path(__file__).resolve().parent
LOG = logging.getLogger(__name__)
MAX_BODY = 64_000


class MaskedLlmClient:
    def __init__(self, base_url):
        self.base_url = base_url

    def complete(self, text):
        return self._send("complete", text)

    def embed(self, text):
        return self._send("embed", text)

    def _send(self, operation, text):
        document = mask(text)
        body = json.dumps({"input": document.text}).encode("utf-8")
        request = Request(
            f"{self.base_url}/{operation}",
            body,
            {"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=5) as response:
            result = json.load(response)
        LOG.info("Sent masked %s request", operation)
        return document, result


class DocumentStore:
    def __init__(self, filename):
        self.filename = filename
        descriptor = os.open(filename, os.O_CREAT | os.O_RDWR, 0o600)
        os.close(descriptor)
        with self.connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS documents "
                       "(id TEXT PRIMARY KEY, masked TEXT NOT NULL, mapping TEXT NOT NULL)")

    def connect(self):
        return sqlite3.connect(self.filename)

    def save(self, document):
        document_id = uuid4().hex
        with self.connect() as db:
            db.execute("INSERT INTO documents VALUES (?, ?, ?)",
                       (document_id, document.text, json.dumps(document.token_map)))
        return document_id

    def mapping(self, document_id):
        with self.connect() as db:
            row = db.execute("SELECT mapping FROM documents WHERE id = ?", (document_id,)).fetchone()
        return json.loads(row[0]) if row else None


class JsonHandler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def send_bytes(self, status, content, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(content)

    def reply(self, status, value):
        self.send_bytes(status, json.dumps(value).encode(), "application/json")

    def read_body(self):
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 < size <= MAX_BODY:
            raise ValueError("Invalid request size.")
        return self.rfile.read(size)


class DemoProvider(JsonHandler):
    def do_POST(self):
        if self.path not in ("/complete", "/embed"):
            self.reply(404, {"error": "Unknown operation."})
            return
        payload = self.read_body()
        self.reply(200, {"received": json.loads(payload)})


def reviewer_handler(client, store, dev):
    class Reviewer(JsonHandler):
        def do_GET(self):
            if self.path != "/":
                self.reply(404, {"error": "Page not found."})
                return
            self.send_bytes(200, (ROOT / "review.html").read_bytes(), "text/html; charset=utf-8")

        def do_POST(self):
            if self.headers.get_content_type() != "application/json":
                self.reply(415, {"error": "Expected JSON."})
                return
            try:
                value = json.loads(self.read_body())
                if not isinstance(value, dict):
                    raise ValueError("Invalid request.")
                if self.path == "/analyze":
                    self.analyze(value)
                elif self.path == "/reveal":
                    mapping = store.mapping(str(value.get("id", "")))
                    self.reply(200 if mapping is not None else 404,
                               {"mapping": mapping} if mapping is not None
                               else {"error": "Document not found."})
                else:
                    self.reply(404, {"error": "Unknown operation."})
            except ValueError:
                self.reply(400, {"error": "Provide valid text without reserved placeholders."})
            except OSError:
                LOG.error("Local analysis request failed")
                self.reply(502, {"error": "Analysis unavailable."})

        def analyze(self, value):
            text = value.get("text")
            if not isinstance(text, str) or not text.strip():
                raise ValueError("Document text required.")
            document, completion = client.complete(text)
            _, embedding = client.embed(text)
            result = {"id": store.save(document), "masked": document.text}
            if dev:
                result["payloads"] = {
                    "completion": completion["received"],
                    "embedding": embedding["received"],
                }
            self.reply(200, result)

    return Reviewer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--dev", action="store_true")
    parser.add_argument("--database", default="review.sqlite3")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with ThreadingHTTPServer(("127.0.0.1", 0), DemoProvider) as provider:
        thread = threading.Thread(target=provider.serve_forever, daemon=True)
        thread.start()
        try:
            client = MaskedLlmClient(f"http://127.0.0.1:{provider.server_port}")
            handler = reviewer_handler(client, DocumentStore(args.database), args.dev)
            with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as app:
                print(f"Reviewer available at http://127.0.0.1:{app.server_port}", flush=True)
                app.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            provider.shutdown()


if __name__ == "__main__":
    main()
