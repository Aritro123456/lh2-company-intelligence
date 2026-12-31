import json

import pytest

from app.judgment import validate


def test_single_source_and_invalid_quote():
    quote = "Manual approvals take days."
    sources = {"homepage": {"excerpt": quote}}
    result = {
        "fit": "fit",
        "confidence": 95,
        "evidence": [{"source": "homepage", "quote": quote}],
        "reasoning": "Approval routing could shorten delays.",
        "follow_up_question": "How many approvals occur each week?",
    }
    verdict = validate(json.dumps(result), sources)
    assert verdict["fit"] == "uncertain"
    assert verdict["confidence"] == 40
    result["evidence"][0]["quote"] = "Invented evidence"
    with pytest.raises(ValueError):
        validate(json.dumps(result), sources)
