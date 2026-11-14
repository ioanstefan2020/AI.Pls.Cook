"""Beta distribution statistics for source reliability intervals."""

import math


def _betacf(a: float, b: float, x: float) -> float:
    """Numerical Recipes continued fraction, evaluated with Lentz's method."""
    tiny = 1e-300
    qab = a + b
    qap = a + 1
    qam = a - 1
    c = 1.0
    d = 1 - qab * x / qap
    if abs(d) < tiny:
        d = tiny
    d = 1 / d
    result = d

    for m in range(1, 1001):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1 / d
        result *= d * c

        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1 + aa * d
        if abs(d) < tiny:
            d = tiny
        c = 1 + aa / c
        if abs(c) < tiny:
            c = tiny
        d = 1 / d
        delta = d * c
        result *= delta
        if abs(delta - 1) < 3e-14:
            return result

    raise ArithmeticError("beta continued fraction did not converge")


def beta_cdf(x: float, a: float, b: float) -> float:
    """Regularized incomplete beta I_x(a, b)."""
    if not (math.isfinite(a) and math.isfinite(b) and a > 0 and b > 0):
        raise ValueError("a and b must be finite and positive")
    if not (math.isfinite(x) and 0 <= x <= 1):
        raise ValueError("x must be in [0, 1]")
    if x == 0 or x == 1:
        return float(x)
    if x > (a + 1) / (a + b + 2):
        return 1 - beta_cdf(1 - x, b, a)

    front = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)
    )
    return front * _betacf(a, b, x) / a


def beta_ppf(q: float, a: float, b: float) -> float:
    """Inverse beta CDF by bisection."""
    if not (math.isfinite(q) and 0 <= q <= 1):
        raise ValueError("q must be in [0, 1]")
    if not (math.isfinite(a) and math.isfinite(b) and a > 0 and b > 0):
        raise ValueError("a and b must be finite and positive")
    if q == 0 or q == 1:
        return float(q)

    low, high = 0.0, 1.0
    for _ in range(200):
        middle = (low + high) / 2
        if middle == low or middle == high:
            break
        value = beta_cdf(middle, a, b)
        if abs(value - q) < 1e-10:
            return middle
        if value < q:
            low = middle
        else:
            high = middle
    return (low + high) / 2


def credible_interval(a: float, b: float, mass: float = 0.9) -> tuple[float, float]:
    """Equal-tailed interval containing the requested probability mass."""
    if not (math.isfinite(mass) and 0 <= mass <= 1):
        raise ValueError("mass must be in [0, 1]")
    tail = (1 - mass) / 2
    return beta_ppf(tail, a, b), beta_ppf(1 - tail, a, b)
