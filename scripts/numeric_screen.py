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

def shared_count_denominator(percentages, maximum):
    """Find common possible denominators under one unweighted pooled count per row.

    Inclusive ties are conservative. Does not test averages, different
    denominators, weights, or the actual aggregation rule.
    """
    if type(maximum) is not int or not 1 <= maximum <= 100000:
        raise ValueError("Require exact integer maximum from 1 to 100000")
    if not isinstance(percentages, (list, tuple)) or not 1 <= len(percentages) <= 100:
        raise ValueError("Supply 1–100 displayed percentages")
    intervals = [rounded_interval(p) for p in percentages]
    if any(hi < 0 or lo > 100 for lo, hi in intervals):
        raise ValueError("Percentages must overlap [0, 100]")
    def possible(n, interval):
        lo, hi = interval
        a = max(0, -(-lo*n//100))
        b = min(n, hi*n//100)
        return a <= b
    candidates = [n for n in range(1, maximum+1)
                  if all(possible(n, interval) for interval in intervals)]
    return {"status": OUTCOME,
            "classification": "compatible_with_rounding" if candidates
            else "not_explained_by_rounding_under_assumptions",
            "maximum_denominator": maximum, "possible_shared_denominators": candidates,
            "assumptions": "Each displayed percentage is one exact unweighted count divided by the same positive integer denominator; nearest-last-decimal rounding, inclusive ties.",
            "limitations": "No actual denominator inferred. Averages of subgroup scores, model-specific denominators, weighting and other aggregation rules are not this model."}

def grouped_count_percent(groups, percent, *, aggregation):
    """Check explicitly supplied exact group counts, with a declared aggregation."""
    if aggregation not in ("pooled", "macro"):
        raise ValueError("Choose pooled or macro aggregation explicitly")
    if not isinstance(groups, (list, tuple)) or not 1 <= len(groups) <= 100:
        raise ValueError("Supply 1–100 count/denominator groups")
    for pair in groups:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError("Each group must contain count and denominator")
        k, n = pair
        if type(k) is not int or type(n) is not int or not 0 <= k <= n or n <= 0:
            raise ValueError("Require exact integers, 0 <= count <= denominator, denominator > 0")
    if aggregation == "pooled":
        expected = Fraction(100*sum(k for k,n in groups), sum(n for k,n in groups))
    else:
        expected = sum(Fraction(100*k,n) for k,n in groups)/len(groups)
    result = compare((expected, expected), rounded_interval(percent),
                     "Exact per-group counts; " + aggregation + " aggregation; percentages use nearest-last-decimal rounding.")
    result["aggregation"] = aggregation
    result["limitations"] = "Tests supplied counts only; does not infer actual group sizes, predictions or aggregation rules."
    return result

def ratio_check(numerator, denominator, ratio):
    a,b = rounded_interval(numerator)
    c,d = rounded_interval(denominator)
    if c <= 0:
        raise ValueError("The whole denominator interval must be positive")
    candidates = (a/c, a/d, b/c, b/d)
    return compare((min(candidates),max(candidates)), rounded_interval(ratio),
                   "Ratio equals numerator / denominator, both measured in the stated compatible units, using nearest-last-decimal rounding.")

def relative_change_check(baseline, final, percent):
    """Check 100*(final-baseline)/baseline, not percentage-point difference."""
    a,b = rounded_interval(baseline)
    c,d = rounded_interval(final)
    if a <= 0:
        raise ValueError("The whole baseline interval must be positive")
    # The ratio is monotone in final, but if final is negative the
    # denominator extremum reverses. Evaluate all four endpoints.
    corners = [100*(v/u-1) for u in (a,b) for v in (c,d)]
    return compare((min(corners),max(corners)), rounded_interval(percent),
                   "Relative percentage change is 100*(final-baseline)/baseline for the same metric and comparison; nearest-last-decimal rounding.")

def component_percent(part, remainder, percent):
    """Bound 100*part/(part+remainder) with independent displayed rounding.

    The part occurs in numerator and denominator, so independent ratio bounds
    for the sum would double-count its uncertainty.
    """
    a,b = rounded_interval(part)
    c,d = rounded_interval(remainder)
    if min(a,c)<0 or a+c<=0:
        raise ValueError("Require nonnegative component intervals and a positive total")
    expected = (100*a/(a+d), 100*b/(b+c))
    return compare(expected, rounded_interval(percent),
                   "Part and remainder are additive in the same units and sample; percentage is 100*part/(part+remainder); nearest-last-decimal rounding.")

def shared_affine_check(offset, scale, observations):
    """Check if all displayed pairs can share y = offset + scale*x.

    All inputs are rounded decimal strings in consistent units. With scale
    strictly positive, each pair gives two linear half-plane constraints on
    the shared offset and scale. Clip the initial rounding rectangle exactly.
    """
    a,b = rounded_interval(offset)
    c,d = rounded_interval(scale)
    if c <= 0:
        raise ValueError("The whole scale interval must be positive")
    if not isinstance(observations, (list, tuple)) or not 1 <= len(observations) <= 100:
        raise ValueError("Supply 1–100 displayed (x, y) pairs")
    polygon = [(a,c),(b,c),(b,d),(a,d)]
    def clip(vertices, slope, intercept, sign):
        def f(v):
            return sign*(v[0]+slope*v[1]-intercept)
        if not vertices:
            return []
        out = []
        for u,v in zip(vertices,vertices[1:]+vertices[:1]):
            fu,fv=f(u),f(v)
            if fu>=0:
                out.append(u)
            if (fu<0<fv) or (fv<0<fu):
                t=fu/(fu-fv)
                out.append(tuple(x+t*(y-x) for x,y in zip(u,v)))
        return out
    for pair in observations:
        if not isinstance(pair, (list, tuple)) or len(pair)!=2:
            raise ValueError("Each observation must be a displayed (x,y) pair")
        xlo,xhi=rounded_interval(pair[0]);ylo,yhi=rounded_interval(pair[1])
        polygon=clip(polygon,xhi,ylo,1)
        polygon=clip(polygon,xlo,yhi,-1)
    witness = None
    if polygon:
        off,k=polygon[0]
        witness={"offset_exact":str(off),"scale_exact":str(k)}
    return {"status":OUTCOME,
            "classification":"compatible_with_rounding" if polygon else "not_explained_by_rounding_under_assumptions",
            "observation_count":len(observations),
            "feasibility_witness":witness,
            "assumptions":"All pairs share one offset and strictly positive scale; x and y units are consistent; nearest-last-decimal rounding with inclusive ties.",
            "limitations":"A feasible witness is not a parameter estimate or statement about the actual measurements; an empty set only rejects the specified model."}

def score_bounds(groups, reported_max):
    """Check exact scoring bounds using counts and per-component maxima.

    This tests the disclosed scoring table, not actual scores or data.
    Each group is (number of components, exact maximum).
    """
    if not isinstance(groups, (list, tuple)) or not 1 <= len(groups) <= 100:
        raise ValueError("Supply 1–100 scoring groups")
    if type(reported_max) is not int or reported_max < 0:
        raise ValueError("Reported maximum must be an exact nonnegative integer")
    validated = []
    for group in groups:
        if not isinstance(group, (tuple, list)) or len(group) != 2:
            raise ValueError("Each group must contain count and maximum")
        n, maximum = group
        if type(n) is not int or type(maximum) is not int or not 1 <= n <= 10000 or not 0 <= maximum <= 1000000:
            raise ValueError("Require exact positive count and nonnegative maximum")
        validated.append((n, maximum))
    calculated = sum(n * maximum for n, maximum in validated)
    return {"status": OUTCOME,
            "classification": "consistent_score_maximum" if calculated == reported_max else "score_maximum_needs_context",
            "component_count": sum(n for n, _ in validated),
            "calculated_maximum": calculated, "reported_maximum": reported_max,
            "assumptions": "All components can attain their listed maxima together; no additional weighting, scaling or constraints.",
            "limitations": "Checks stated score bounds only, not actual score implementation, study results, or research integrity."}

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
    change=sub.add_parser("relative-change")
    change.add_argument("baseline"); change.add_argument("final"); change.add_argument("percent")
    f=sub.add_parser("component-percent")
    f.add_argument("part"); f.add_argument("remainder"); f.add_argument("percent")
    sa=sub.add_parser("shared-affine")
    sa.add_argument("offset"); sa.add_argument("scale");sa.add_argument("pairs",nargs="+",help="Each token x:y in compatible units")
    args=p.parse_args()
    try:
        result = (sum_check(args.components,args.total) if args.mode=="sum"
                  else count_percent(args.numerator,args.denominator,args.percent) if args.mode=="count-percent"
                  else relative_change_check(args.baseline,args.final,args.percent) if args.mode=="relative-change"
                  else component_percent(args.part,args.remainder,args.percent) if args.mode=="component-percent"
                  else shared_affine_check(args.offset,args.scale,[z.split(":") for z in args.pairs]) if args.mode=="shared-affine"
                  else ratio_check(args.numerator,args.denominator,args.ratio))
    except ValueError as exc:
        p.error(str(exc))
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__ == "__main__":
    main()
