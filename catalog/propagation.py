"""First-order acceleration uncertainty from aligned sensitivities and timing errors."""

from math import fsum, isfinite, sqrt


def numerical_sensitivities(function, values, errors):
    """Evaluate local sensitivities in native units and check step convergence."""
    sensitivities = {}
    for label, error in errors.items():
        center = values[label]
        slopes = []
        for fraction in (2, 1):
            step = fraction * max(0.01 * error, abs(center) * 1e-5)
            high, low = center + step, center - step
            if high == low:
                raise ValueError(f"cannot resolve a numerical step for {label}")
            slopes.append((function({**values, label: high}) - function({**values, label: low})) / (high - low))
        # Check changes in the uncertainty contribution, in acceleration units.
        if not all(map(isfinite, slopes)) or abs(slopes[0] - slopes[1]) * error > max(1e-7, abs(slopes[1] * error) * 1e-3):
            raise ValueError(f"local derivative is unstable for {label}")
        sensitivities[label] = slopes[1]
    return sensitivities


def propagate(sensitivities, errors, correlation=None):
    """Return uncertainty and method for inputs ordered by the mapping keys.

    Correlation coefficients must come from a verified source with this same
    parameter order and error scale. Sensitivity and error units must match.
    """
    labels = tuple(sensitivities)
    if not labels or set(labels) != errors.keys():
        raise ValueError("sensitivities and errors must cover the same parameters")
    terms = []
    for label in labels:
        sensitivity, error = sensitivities[label], errors[label]
        if not isfinite(sensitivity) or not isfinite(error) or error <= 0:
            raise ValueError(f"invalid sensitivity or standard deviation for {label}")
        terms.append(sensitivity * error)
    diagonal = fsum(value**2 for value in terms)
    if correlation is None:
        return {"method": "diagonal_only", "standard_uncertainty": sqrt(diagonal)}
    size = len(labels)
    if len(correlation) != size or any(len(row) != size for row in correlation):
        raise ValueError("correlation dimensions must match the parameter order")
    if any(not isfinite(value) or abs(value) > 1 + 1e-8 for row in correlation for value in row):
        raise ValueError("invalid correlation coefficient")
    if any(abs(correlation[i][i] - 1) > 1e-8 for i in range(size)) or any(
        abs(correlation[i][j] - correlation[j][i]) > 1e-8
        for i in range(size) for j in range(i)
    ):
        raise ValueError("correlation must be symmetric with unit diagonal")
    variance = diagonal + 2 * fsum(
        terms[i] * terms[j] * correlation[i][j] for i in range(size) for j in range(i)
    )
    if variance < -1e-8 * diagonal:
        raise ValueError("correlation gives a negative propagated variance")
    return {"method": "full_covariance", "standard_uncertainty": sqrt(max(variance, 0))}


def spin_predictive_uncertainty(period_s, field_gauss, timing_variance, coefficient_covariance,
                                intrinsic_scatter, conversion):
    """Combine independent timing and calibration contributions for a held-out pulsar.

    Timing variance is in squared output acceleration units and must already
    include the shared dependence of the field proxy and Shklovskii term.
    Coefficient covariance is ordered (slope, intercept) in native units.
    """
    if (not all(map(isfinite, (period_s, field_gauss, timing_variance, intrinsic_scatter, conversion)))
            or min(period_s, conversion) <= 0 or min(field_gauss, timing_variance, intrinsic_scatter) < 0):
        raise ValueError("invalid spin predictive uncertainty inputs")
    (slope_var, cross), (reverse_cross, intercept_var) = coefficient_covariance
    if (not all(map(isfinite, (slope_var, cross, reverse_cross, intercept_var)))
            or min(slope_var, intercept_var) < 0 or cross != reverse_cross
            or abs(cross) > sqrt(slope_var) * sqrt(intercept_var) * (1 + 1e-12)):
        raise ValueError("invalid slope and intercept covariance")
    coefficient_variance = fsum((field_gauss**2 * slope_var, 2 * field_gauss * cross, intercept_var))
    scale = conversion / period_s
    components = {
        "timing_and_astrometry": sqrt(timing_variance),
        "calibration_coefficients": scale * sqrt(max(coefficient_variance, 0)),
        "predictive_scatter": scale * intrinsic_scatter,
    }
    return {
        "components": components,
        "standard_uncertainty": sqrt(fsum(value**2 for value in components.values())),
    }
