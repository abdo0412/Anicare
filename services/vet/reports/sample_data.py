"""
SAMPLE data for the campaign report (including Annex 1 holder list).
"""
from .calculations import SPECIES, campaign_balance, pad, species_results

BATCHES = [
    {"vaccine": "FMD vaccine (sample)", "batch_no": "LOT-A-001", "expiry": "30/06/2027",
     "vials_received": 100, "doses_per_vial": 10, "doses_used": 850,
     "sealed_returned": 8, "empty_returned": 85, "broken_lost": 2, "counted_remaining": 130},
    {"vaccine": "PPR vaccine (sample)", "batch_no": "LOT-B-014", "expiry": "31/12/2027",
     "vials_received": 300, "doses_per_vial": 10, "doses_used": 2900,
     "sealed_returned": 5, "empty_returned": 285, "broken_lost": 1, "counted_remaining": 89},
]

SPECIES_DATA = {
    "Cattle": {"target": 1200, "presented": 1100, "vaccinated": 850},
    "Sheep": {"target": 3400, "presented": 3100, "vaccinated": 2900},
}

SAMPLE_HOLDERS = [
    {
        "farmer_id": 1,
        "farmer_name": "Kamel Boudiaf / كمال بوضياف",
        "wilaya": "Alger",
        "phone": "+213661102030",
        "presented_count": 15,
        "vaccinated_count": 15,
        "doses_administered": 15,
        "batch_numbers": "LOT-A-001",
        "animal_tags": "DZ-16-001 .. DZ-16-015",
    },
    {
        "farmer_id": 2,
        "farmer_name": "Rachid Mansouri / رشيد منصوري",
        "wilaya": "Alger",
        "phone": "+213661405060",
        "presented_count": 25,
        "vaccinated_count": 24,
        "doses_administered": 24,
        "batch_numbers": "LOT-B-014",
        "animal_tags": "DZ-16-101 .. DZ-16-124",
    },
]


def build_context(coverage_basis="target"):
    species_rows = [
        {"species": name, **SPECIES_DATA.get(name, {"target": 0, "presented": 0, "vaccinated": 0})}
        for name in SPECIES
    ]
    balance = campaign_balance(BATCHES)
    return {
        "template_notice": ("ANICAR project template - not an official government form. "
                            "Working template: adapt and validate with the competent "
                            "Algerian veterinary service before official use."),
        "campaign": {
            "wilaya": "Sample Wilaya",
            "daira_communes": "Sample Daira / Commune A, Commune B",
            "reference_objective": "CAMP-2026-01 / Foot-and-mouth disease and PPR",
            "start_date": "01/03/2027",
            "end_date": "15/03/2027",
            "responsible": "Dr. Sample Name / Sample Veterinary Service",
            "vaccines_used": ", ".join(b["vaccine"] for b in BATCHES),
        },
        "species_rows": species_results(species_rows, basis=coverage_basis),
        "coverage_basis_text": ("target population" if coverage_basis == "target"
                                else "animals presented"),
        "coverage_formula": ("vaccinated / target population x 100" if coverage_basis == "target"
                             else "vaccinated / animals presented x 100"),
        "balance": balance,
        "balance_explanation": "One dose difference on batch LOT-B-014; recount planned.",
        "operations": {
            "farms_visited": "42 farms / 38 farmers reached",
            "sessions_teams": "2 teams, 6 field days, 1 vehicle, 2 cool boxes",
            "cold_chain": "Vaccines kept at 2-8 C in cool boxes with ice packs.",
        },
        "issues": pad(
            [{"issue": "Difficult access to some villages",
              "action": "Tours planned according to the weather",
              "responsible": "Dr. Sample Name"}],
            3, {"issue": "", "action": "", "responsible": ""}),
        "holders": pad(
            SAMPLE_HOLDERS,
            5,
            {
                "farmer_id": "",
                "farmer_name": "",
                "wilaya": "",
                "phone": "",
                "presented_count": "",
                "vaccinated_count": "",
                "doses_administered": "",
                "batch_numbers": "",
                "animal_tags": "",
            },
        ),
        "conclusion": "Campaign carried out according to the calendar. Follow-up planned.",
        "annexes": {"annex1": True, "batch_record": True, "registers": True, "other": ""},
        "prepared_by": "Dr. Sample Name / Responsible veterinarian / 16/03/2027",
    }
