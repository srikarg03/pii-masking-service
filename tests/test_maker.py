from pathlib import Path

from masker import mask

FIXTURE = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "sample_agreement.txt"
)


def test_masks_emails_and_reuses_tokens():
    result = mask(FIXTURE.read_text(encoding="utf-8"))

    assert result.text == (
        "Contact: [EMAIL_1].\n"
        "Send a copy to [EMAIL_1] and [EMAIL_2].\n"
        "The investment tracks the S&P 500.\n"
    )
    assert result.token_map == {
        "[EMAIL_1]": "jane@example.com",
        "[EMAIL_2]": "records@example.org",
    }


def test_token_numbering_starts_over_for_each_document():
    mask("First document: jane@example.com.")
    result = mask("Second document: records@example.org.")

    assert result.text == "Second document: [EMAIL_1]."
    assert result.token_map == {"[EMAIL_1]": "records@example.org"}