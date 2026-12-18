"""Propagate timing-input uncertainties from a consistent fit representation."""

from math import isclose
import re

from catalog.propagation import numerical_sensitivities, propagate
from database.timing_inventory import formal_uncertainty

FILE_UNITS = {
    "F0": "Hz", "F1": "Hz/s", "PX": "mas",
    "PMRA": "mas/yr", "PMDEC": "mas/yr", "PMELONG": "mas/yr", "PMELAT": "mas/yr",
    "PB": "d", "PBDOT": "", "A1": "ls", "EPS1": "", "EPS2": "", "M2": "solMass", "SINI": "", "KIN": "deg", "ECC": "",
}
TABLE_ERROR = re.compile(r"([+-]?\d+(?:\.\d+)?)\((\d+)\)([eEdD][+-]?\d+)?")


def native_inputs(fields):
    values, errors = {}, {}
    for label, field in fields.items():
        if label == "BINARY":
            continue
        if "value_token" in field:
            value = float(field["value_token"].upper().replace("D", "E"))
            error = formal_uncertainty(field)
        else:
            match = TABLE_ERROR.fullmatch(field["reported"])
            if not match:
                raise ValueError(f"no verified symmetric marginal error for {label}")
            central, digits, exponent = match.groups()
            power = int(exponent[1:]) if exponent else 0
            value = float(central) * 10.0**power
            error = int(digits) * 10.0**(power - len(central.partition(".")[2]))
            if label == "P0" and field["units"] == "ms":
                value /= 1000
                error /= 1000
        if not error:
            raise ValueError(f"no verified marginal error for {label}")
        values[label], errors[label] = value, float(error)
    return values, errors


def embedded_inputs(product, fields):
    if (product.get("matrix_diagnostics") or {}).get("status") != "passes_numerical_checks":
        raise ValueError("matrix numerical validation unavailable or unsuccessful")
    raw = product.get("embedded_fields") or {}
    if any(len(raw.get(label, [])) != 1 for label in fields):
        raise ValueError("missing or ambiguous embedded timing field")
    embedded = {label: raw[label][0] for label in fields}
    if "BINARY" in fields and embedded["BINARY"]["value_token"] != fields["BINARY"]["value_token"]:
        raise ValueError("embedded binary model differs")
    values, errors = native_inputs(embedded)
    standalone_values, _ = native_inputs(fields)
    if values != standalone_values:
        raise ValueError("embedded and adopted central timing values differ")
    for label, error in errors.items():
        matches = [p for p in product["matrix_parameters"] if p["label"] == label]
        if len(matches) != 1:
            raise ValueError(f"missing or duplicate matrix label {label}")
        parameter = matches[0]
        if parameter["units"].replace(" ", "") != FILE_UNITS[label]:
            raise ValueError(f"unverified matrix units for {label}: {parameter['units']}")
        if not isclose(parameter["sigma"], error, rel_tol=1e-8):
            raise ValueError(f"matrix and embedded error scales differ for {label}")
        errors[label] = parameter["sigma"]
    pairs = {frozenset(p["parameters"]): p["coefficient"] for p in product["tracked_coefficients"]}
    try:
        matrix = [[1.0 if a == b else pairs[frozenset((a, b))] for b in errors] for a in errors]
    except KeyError as error:
        raise ValueError("required correlation coefficients are unavailable") from error
    return embedded, values, errors, matrix


def timing_uncertainty(fields, products, evaluate):
    rejected = []
    for product in products:
        try:
            embedded, values, errors, matrix = embedded_inputs(product, fields)
            result = evaluate(values)
            sensitivities = numerical_sensitivities(lambda v: acceleration(evaluate, v),
                                                     values, errors)
            uncertainty = propagate(sensitivities, errors, matrix)
        except (ValueError, KeyError, TypeError) as error:
            rejected.append({"matrix_path": product["matrix_path"], "reason": str(error)})
            continue
        return {
            **uncertainty, "source": "embedded_timing_model",
            "matrix_sha256": product["matrix_sha256"], "matrix_path": product["matrix_path"],
            "embedded_model_sha256": product["embedded_model_sha256"], "embedded_timing_fields": embedded,
            "embedded_central_value": result["result"]["line_of_sight_mm_s_yr"],
            "input_standard_deviations": errors, "sensitivities": sensitivities,
        }
    try:
        values, errors = native_inputs(fields)
        sensitivities = numerical_sensitivities(lambda v: acceleration(evaluate, v),
                                                 values, errors)
        uncertainty = propagate(sensitivities, errors)
    except (ValueError, KeyError, TypeError) as error:
        return {"method": "unavailable", "reason": str(error), "unusable_products": rejected}
    return {**uncertainty, "source": "reported_marginal_errors", "unusable_products": rejected,
            "input_standard_deviations": errors, "sensitivities": sensitivities}


def acceleration(evaluate, values):
    result = evaluate(values)["result"].get("line_of_sight_mm_s_yr")
    if result is None:
        raise ValueError("perturbed inputs fall outside the calculation domain")
    return result
