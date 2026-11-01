"""
Pure Python calculations for the campaign report (no Django needed).
Every number printed on the report is COMPUTED here, never typed by hand.
Later, services.py in the Django app will fill these functions with data
from the database (Sum / Count queries) - the functions themselves stay the same.
"""

SPECIES = ["Cattle", "Sheep", "Goats", "Camels", "Poultry / other"]


def percent(numerator, denominator):
    """Return a percentage as a float, or None when the denominator is 0 or missing."""
    if not denominator:
        return None
    return numerator / denominator * 100


def format_percent(value):
    """70.83 -> '70.8 %'. None -> '-' (nothing to divide by)."""
    if value is None:
        return "-"
    return f"{value:.1f} %"


def species_results(rows, basis="target"):
    """
    rows:  list of dicts with keys species, target, presented, vaccinated
    basis: "target"    -> coverage = vaccinated / target population x 100
           "presented" -> coverage = vaccinated / animals presented x 100
    The report form asks us to STATE which denominator is used, so the
    basis is also returned and printed under the table.
    Returns one dict per species plus a TOTAL row.
    """
    if basis not in ("target", "presented"):
        raise ValueError("basis must be 'target' or 'presented'")

    result = []
    total = {"species": "TOTAL", "target": 0, "presented": 0, "vaccinated": 0}
    for r in rows:
        if r["vaccinated"] > r["presented"]:
            # Data error: better to see it in the tests than to print a wrong report.
            raise ValueError(f"{r['species']}: vaccinated cannot exceed presented")
        for key in ("target", "presented", "vaccinated"):
            total[key] += r[key]
        result.append(_species_line(r, basis))
    result.append(_species_line(total, basis))
    return result


def _species_line(r, basis):
    denominator = r["target"] if basis == "target" else r["presented"]
    return {
        "species": r["species"],
        "target": r["target"],
        "presented": r["presented"],
        "vaccinated": r["vaccinated"],
        "not_vaccinated": r["presented"] - r["vaccinated"],
        "coverage": format_percent(percent(r["vaccinated"], denominator)),
    }


def batch_balance(batch):
    """
    One vaccine batch. Input keys:
      vaccine, batch_no, expiry, vials_received, doses_per_vial,
      doses_used, sealed_returned, empty_returned, broken_lost,
      counted_remaining (optional: doses physically counted at closing)

    PROPOSAL (to be confirmed by Member A and the veterinarian):
      total doses received = vials received x doses per vial
      expected remaining   = total received - doses used - (broken/lost vials x doses per vial)
    Unused sealed vials are part of the remaining doses, so they are NOT subtracted.
    Empty vials are only counted for audit and are NEVER subtracted again.
    """
    per_vial = batch["doses_per_vial"]
    total_received = batch["vials_received"] * per_vial
    lost_doses = batch["broken_lost"] * per_vial
    expected = total_received - batch["doses_used"] - lost_doses
    counted = batch.get("counted_remaining")
    return {
        **batch,
        "total_received": total_received,
        "expected_remaining": expected,
        "counted_remaining": counted,
        "discrepancy": None if counted is None else counted - expected,
    }


def campaign_balance(batches):
    """Balance of every batch + campaign totals for the three summary lines."""
    lines = [batch_balance(b) for b in batches]
    counted_known = all(line["counted_remaining"] is not None for line in lines)
    expected = sum(line["expected_remaining"] for line in lines)
    counted = sum(line["counted_remaining"] for line in lines) if counted_known else None
    return {
        "lines": lines,
        "expected_remaining": expected,
        "counted_remaining": counted,
        "discrepancy": None if counted is None else counted - expected,
    }


def pad(rows, minimum, empty):
    """Add empty rows so that a table always leaves space for handwriting."""
    rows = list(rows)
    while len(rows) < minimum:
        rows.append(dict(empty))
    return rows
