# PII Masking & Security Service

Service 1 of the Compliance Document Review App assessment. The Python service detects identifiers in synthetic plain-text agreements, replaces them with document-scoped tokens, and sends masked text through a shared HTTP client for completion and embedding requests.

## Run the demo

Requires Python 3.10 or later. The demo uses the standard library and a local simulated provider.

```sh
python3 service.py --dev
```

Open [the local reviewer](http://127.0.0.1:8000), click **Analyze document**, and inspect the masked document and the two payloads received by the local provider. Click **Restore identifiers** to rehydrate the document in the reviewer panel. The **Development payload viewer** is enabled by the `--dev` flag.

SQLite stores the masked document and token map server-side. The analysis response contains the masked text and document ID. The browser requests the mapping only when the reviewer restores identifiers.

## Run verification

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pytest
python -B -m pytest -q
```

Tests cover seven identifier types, repeat tokens, address overlap, clean controls, actual outbound HTTP bytes, application logs, and the reviewer API. Use synthetic records with this loopback demo. See [detector limits and deployment assumptions](MASKER_LIMITATIONS.md).
