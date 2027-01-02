import pytest

from evaluation.real_documents_benchmark import digest, load_split, score_case, supported


def test_public_document_cases_keep_families_and_splits_separate():
    development, dev_cases = load_split("dev")
    acceptance, cases = load_split("acceptance")
    assert {doc["family"] for doc in development}.isdisjoint({doc["family"] for doc in acceptance})
    assert len(development) + len(acceptance) == 12
    assert len(dev_cases) == 24
    assert sum(bool(case["claims"]) for case in cases) == 28
    assert sum(not case["claims"] for case in cases) == 8


def test_review_catches_swapped_values_even_with_both_correct_locations():
    sources = [
        {"name": "prices.xlsx", "location": "Rates!A2:B2", "text": "Apple 35 USD"},
        {"name": "prices.xlsx", "location": "Rates!A3:B3", "text": "Banana 17 USD"},
    ]
    case = {"id": "prices", "claims": [
        {"fact": "Apple costs 35 USD", "sources": [dict(sources[0], contains=["Apple", "35 USD"])]},
        {"fact": "Banana costs 17 USD", "sources": [dict(sources[1], contains=["Banana", "17 USD"])]},
    ]}
    answer = "Apple 17 USD and Banana 35 USD."
    row = {"ranked": sources, "cited": sources, "answer": answer}
    review = {"answer_sha256": digest(answer.encode()), "claims_correct": [False, False], "unsupported_additions": False}
    assert score_case(case, row, review) == {
        "hit_at_5": True, "correct_with_source": False, "grounded_claims": [False, False],
    }
    with pytest.raises(ValueError, match="exact answer"):
        score_case(case, row | {"answer": "Apple 35 USD and Banana 17 USD."}, review)


def test_source_on_same_page_needs_the_evidence_fragments():
    expected = {"name": "policy.pdf", "location": "Trang 4", "contains": ["fifteen\u00a0days"]}
    assert supported({"sources": [expected]}, [dict(expected, text="Fifteen\n days to respond")])
    assert not supported({"sources": [expected]}, [dict(expected, text="Five days to respond")])


def test_spreadsheet_evidence_anchors_survive_display_labels():
    expected = {"name": "ratings.xlsx", "location": "Roads!A7:D7", "contains": ["Barnet", "B7: Amber"]}
    excerpt = dict(expected, text="A7 (Area): Barnet\nB7 (Overall): Amber\nD7 (Spend): Green")
    assert supported({"sources": [expected]}, [excerpt])
    assert not supported({"sources": [dict(expected, contains=["B7: Green"])]}, [excerpt])
