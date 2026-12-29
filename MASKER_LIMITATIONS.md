# Masker limitations

- The detector accepts plain text. PDF layout, OCR, spreadsheets, international addresses and phone numbers, and obfuscated identifiers require additional detection.
- Name recognition starts with labeled fields and matches later mentions in the same spelling. Unlabeled names, alternate spellings, initials, and many international name formats can be missed.
- Address matching covers common US street suffixes and may miss apartment, city, or postal information. A street span that begins before a known name takes priority over the nested name.
- Phone matching uses North American formats. Account matching expects the assessment's `#AC-99120` pattern. SSN matching checks the hyphenated shape without validating issuance.
- Dollar amounts are masked when a recognized client is directly followed by a supported verb such as “invested” and then an amount. Other sentence structures are outside this heuristic.
- Tests verify fixture values in the serialized requests and logs. Broader data coverage would require representative evaluations before use with real records.
- This single-user demo binds to loopback and uses a local simulated provider. SQLite stores the token maps under local file permissions. The reveal endpoint uses an opaque document ID. A shared deployment would require authenticated reviewers, per-document authorization, encryption at rest, and retention controls.
