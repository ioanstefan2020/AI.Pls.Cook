"""R-018: Beta distribution interval calculations."""

import math

import pytest

from gridtrust.lake.stats import beta_cdf, beta_ppf, credible_interval


def test_R018_cdf_balanced_beta():
    assert beta_cdf(0.5, 2, 2) == pytest.approx(0.5, abs=1e-12)


def test_R018_uniform_quantiles():
    for q in (0.0, 0.01, 0.2, 0.5, 0.9, 0.99, 1.0):
        assert beta_ppf(q, 1, 1) == pytest.approx(q, abs=1e-10)


def test_R018_quantile_symmetry():
    for a, b in ((0.5, 3.5), (7.5, 2.5), (500, 450)):
        for q in (0.01, 0.2, 0.5, 0.9, 0.99):
            assert beta_ppf(q, a, b) == pytest.approx(1 - beta_ppf(1 - q, b, a), abs=1e-10)


def test_R018_credible_interval_independent_integration():
    a, b = 7.5, 2.5
    low, high = credible_interval(a, b)
    assert low < a / (a + b) < high
    assert low == pytest.approx(0.5, abs=0.02)
    assert high == pytest.approx(0.93, abs=0.02)

    # Composite Simpson integration uses the density, independently of betacf.
    log_normalizer = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)

    def density(x: float) -> float:
        if x == 0 or x == 1:
            return 0.0
        return math.exp(log_normalizer + (a - 1) * math.log(x) + (b - 1) * math.log1p(-x))

    def integrated_cdf(x: float) -> float:
        n = 4000
        step = x / n
        total = density(0) + density(x)
        for i in range(1, n):
            total += (4 if i % 2 else 2) * density(i * step)
        return total * step / 3

    assert integrated_cdf(low) == pytest.approx(0.05, abs=1e-7)
    assert integrated_cdf(high) == pytest.approx(0.95, abs=1e-7)


def test_R018_cdf_monotonic_and_shape_extremes():
    for a, b in ((0.5, 0.5), (0.5, 500), (500, 0.5), (500, 500)):
        values = [beta_cdf(x, a, b) for x in (0, 0.01, 0.1, 0.5, 0.9, 0.99, 1)]
        assert values[0] == 0
        assert values[-1] == 1
        assert all(left <= right for left, right in zip(values, values[1:], strict=False))
        for q in (0.05, 0.5, 0.95):
            x = beta_ppf(q, a, b)
            assert 0 <= x <= 1
            assert beta_cdf(x, a, b) == pytest.approx(q, abs=1e-8)
