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
        "ai_need": "Identify delayed cases",
        "process": "Case review",
        "solution": "Route cases for review",
        "reasoning": "Approval routing could shorten delays.",
        "follow_up_question": "How many approvals occur each week?",
    }
    verdict = validate(json.dumps(result), sources)
    assert verdict["fit"] == "uncertain"
    assert verdict["confidence"] == 40
    result["evidence"][0]["quote"] = "Invented evidence"
    with pytest.raises(ValueError):
        validate(json.dumps(result), sources)


def test_product_features_do_not_prove_internal_needs():
    sources = {
        "homepage": {"excerpt": "Automate deployment with our product."},
        "wikipedia": {"excerpt": "The company sells developer tools."},
    }
    result = {
        "fit": "not_fit",
        "confidence": 70,
        "evidence": [{"source": name, "quote": item["excerpt"]} for name, item in sources.items()],
        "ai_need": "Identify delayed cases",
        "process": "Case review",
        "solution": "Route cases for review",
        "reasoning": "The products automate deployment.",
        "follow_up_question": "How are internal approvals handled?",
    }
    verdict = validate(json.dumps(result), sources)
    assert verdict["fit"] == "uncertain"
    assert verdict["confidence"] == 40
