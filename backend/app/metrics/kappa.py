from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class KappaResult:
    kappa: float | None
    sample_size: int
    observed_agreement: float | None
    expected_agreement: float | None
    reason: str | None = None


def cohens_kappa(pairs: list[tuple[str, str]]) -> KappaResult:
    n = len(pairs)
    if n == 0:
        return KappaResult(
            kappa=None,
            sample_size=0,
            observed_agreement=None,
            expected_agreement=None,
            reason="No labeled pairs available",
        )

    labels = sorted({a for a, _ in pairs} | {b for _, b in pairs})
    agree = sum(1 for a, b in pairs if a == b)
    po = agree / n

    pe = 0.0
    for label in labels:
        p_left = sum(1 for a, _ in pairs if a == label) / n
        p_right = sum(1 for _, b in pairs if b == label) / n
        pe += p_left * p_right

    if abs(1.0 - pe) < 1e-12:
        return KappaResult(
            kappa=None,
            sample_size=n,
            observed_agreement=round(po, 4),
            expected_agreement=round(pe, 4),
            reason="Undefined kappa due to zero label variance",
        )

    kappa = (po - pe) / (1.0 - pe)
    return KappaResult(
        kappa=round(kappa, 4),
        sample_size=n,
        observed_agreement=round(po, 4),
        expected_agreement=round(pe, 4),
    )
