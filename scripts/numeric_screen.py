"""Conservative decimal-rounding checks; never infer research misconduct."""
import argparse
import json
import re
from decimal import Decimal, localcontext
from fractions import Fraction

DECIMAL = re.compile(r"[+-]?(?:\d+\.?\d*|\.\d+)\Z")
OUTCOME = "numeric_screening_only_not_fact_or_misconduct_verification"

def rounded_interval(text):
    """Assume nearest-last-displayed-decimal rounding, with inclusive ties."""
    if not isinstance(text, str) or len(text) > 64 or not DECIMAL.fullmatch(text):
        raise ValueError("Use a plain decimal string preserving displayed precision")
    value = Decimal(text)
    half_step = Fraction(10) ** value.as_tuple().exponent / 2
    exact = Fraction(value)
    return exact - half_step, exact + half_step

def bounds_text(bounds):
    # Fraction is the exact machine-readable representation; decimal is display.
    with localcontext() as ctx:
        ctx.prec = 32
        return [{"exact": str(v), "approx": str(Decimal(v.numerator) / Decimal(v.denominator))}
                for v in bounds]

def compare(expected, reported, assumptions):
    a, b = expected
    c, d = reported
    gap = max(Fraction(0), c-b, a-d)
    return {"status": OUTCOME, "classification": "compatible_with_rounding" if not gap
            else "not_explained_by_rounding_under_assumptions",
            "derived_interval": bounds_text(expected), "reported_interval": bounds_text(reported),
            "minimum_gap_exact": str(gap), "assumptions": assumptions,
            "limitations": "Only tests the supplied arithmetic relation and rounding model; check units, denominator, aggregation, sample and context independently."}

def sum_check(components, total):
    if not 1 <= len(components) <= 100:
        raise ValueError("Supply 1–100 rounded components")
    intervals = [rounded_interval(x) for x in components]
    expected = tuple(sum(x[i] for x in intervals) for i in (0, 1))
    return compare(expected, rounded_interval(total),
                   "Components are additive, in identical units and aggregation, with nearest-last-decimal rounding.")

def count_percent(numerator, denominator, percent):
    if type(numerator) is not int or type(denominator) is not int or not 0 <= numerator <= denominator or denominator <= 0:
        raise ValueError("Require exact integer counts, 0 <= numerator <= denominator, denominator > 0")
    expected = Fraction(100*numerator, denominator)
    return compare((expected, expected), rounded_interval(percent),
                   "Counts are exact; percentage uses that denominator, in percent rather than fraction, with nearest-last-decimal rounding.")

def ratio_check(numerator, denominator, ratio):
    a,b = rounded_interval(numerator)
    c,d = rounded_interval(denominator)
    if c <= 0:
        raise ValueError("The whole denominator interval must be positive")
    candidates = (a/c, a/d, b/c, b/d)
    return compare((min(candidates),max(candidates)), rounded_interval(ratio),
                   "Ratio equals numerator / denominator, both measured in the stated compatible units, using nearest-last-decimal rounding.")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="mode", required=True)
    s=sub.add_parser("sum")
    s.add_argument("total")
    s.add_argument("components", nargs="+")
    c=sub.add_parser("count-percent")
    c.add_argument("numerator",type=int); c.add_argument("denominator",type=int); c.add_argument("percent")
    r=sub.add_parser("ratio")
    r.add_argument("numerator"); r.add_argument("denominator"); r.add_argument("ratio")
    args=p.parse_args()
    try:
        result = (sum_check(args.components,args.total) if args.mode=="sum"
                  else count_percent(args.numerator,args.denominator,args.percent) if args.mode=="count-percent"
                  else ratio_check(args.numerator,args.denominator,args.ratio))
    except ValueError as exc:
        p.error(str(exc))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__ == "__main__":
    main()
