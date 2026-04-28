import pytest

from helpers import make_router_decision
from uncle_gpt_api.pathways import build_pathway_from_router_decision


def test_builds_multiplication_pathway_from_nano_selected_route_and_extracted_inputs() -> None:
    result = build_pathway_from_router_decision(
        make_router_decision(route="multiplication", extractedInputs={"numbers": [4, 5]})
    )

    assert result["source"] == "llm_router_pathway"
    assert result["pathwayId"] == "ccss-oa-multiplication-v1"
    assert result["finalAnswer"] == "20"


def test_builds_fraction_addition_pathway_from_nano_selected_route_and_extracted_inputs() -> None:
    result = build_pathway_from_router_decision(
        make_router_decision(
            route="fraction_addition",
            extractedInputs={
                "numbers": [],
                "fractions": [
                    {"numerator": 1, "denominator": 2},
                    {"numerator": 1, "denominator": 4},
                ],
            },
        )
    )

    assert result["pathwayId"] == "ccss-nf-fraction-addition-v1"
    assert result["finalAnswer"] == "3/4"


def test_missing_extracted_inputs_makes_router_decision_invalid_for_execution() -> None:
    with pytest.raises(RuntimeError, match="requires at least 2 extracted numbers"):
        build_pathway_from_router_decision(
            make_router_decision(route="division", extractedInputs={"numbers": [12]})
        )
