"""The DCI search response is the farmer extension's template plus OAN's farmer_reference block."""

import json
from pathlib import Path

from jinja2 import Environment

TEMPLATES = Path(__file__).resolve().parents[2] / "farmer-extension/src/openg2p_registry_farmer_extension/templates"


def test_dci_search_response_is_the_farmer_template_with_the_reference_block_last():
    upstream = (TEMPLATES / "openg2p_farmer_to_dci.json.j2").read_text(encoding="utf-8").rstrip()
    response = (TEMPLATES / "farmer_dci_search_response.j2").read_text(encoding="utf-8")
    assert upstream.endswith("}")
    # Up to the farmer template's closing brace, the response is that template
    # unchanged; after an upstream template change, copy it in again above the block.
    head = upstream[:-1].rstrip() + "\n"
    assert response.startswith(head)
    block = response[len(head):]
    assert block.startswith("{#- The Farmer reference")
    assert '"farmer_reference": {' in block
    assert response.rstrip().endswith("}\n}")


def render_search(expanded):
    template = (TEMPLATES / "farmer_dci_search_response.j2").read_text(encoding="utf-8")
    return json.loads(Environment().from_string(template).render(expanded=expanded))


def test_farm_places_use_their_own_coordinates_or_omit_unknown_geo():
    response = render_search({"land": [
        {"locality": "First plot", "latitude": 0, "longitude": 38.25},
        {"locality": "Second plot", "latitude": 9.25, "longitude": 37.25},
        {"locality": "Unsurveyed plot", "latitude": 9.5},
    ]})
    first, second, unknown = [farm["place"] for farm in response["farm_details"]]
    assert (first["name"], first["geo"]["latitude"], first["geo"]["longitude"]) == ("First plot", 0, 38.25)
    assert (second["name"], second["geo"]["latitude"], second["geo"]["longitude"]) == ("Second plot", 9.25, 37.25)
    assert unknown == {"name": "Unsurveyed plot"}


def test_personal_details_prefer_the_primary_phone():
    expanded = {"first_name": "Sample", "phone_number": "+12025550100", "farmer_phone": [
        {"phone_number": "+12025550101", "is_primary": False},
        {"phone_number": "+12025550102", "is_primary": True},
    ]}
    demographic = render_search(expanded)["farmer_personal_details"]["demographic_info"]
    assert demographic["phone_number"] == ["+12025550102"]


def test_personal_details_do_not_return_an_empty_phone_number():
    demographic = render_search({"first_name": "Sample", "has_personal_phone": True})[
        "farmer_personal_details"]["demographic_info"]
    assert demographic["phone_number"] == []


def test_personal_details_return_email_when_present():
    demographic = render_search({"first_name": "Sample", "email": "sample@example.test"})[
        "farmer_personal_details"]["demographic_info"]
    assert demographic["email"] == "sample@example.test"
    assert "email" not in render_search({"first_name": "Sample"})["farmer_personal_details"]["demographic_info"]


def test_personal_details_use_the_farmer_location_not_the_household_location():
    details = render_search({
        "first_name": "Sample", "locality": "Farmer locality", "latitude": 8, "longitude": 39,
        "household": {"locality": "Household locality", "latitude": 9},
    })["farmer_personal_details"]
    assert details["place"] == {"name": "Farmer locality", "geo": {
        "@type": "spdci:GeoLocation", "latitude": 8, "longitude": 39,
    }}
    assert render_search({"first_name": "Sample", "locality": "Farmer locality"})[
        "farmer_personal_details"]["place"] == {"name": "Farmer locality"}
