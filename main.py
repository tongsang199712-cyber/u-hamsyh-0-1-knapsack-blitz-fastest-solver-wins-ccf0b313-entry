"""0/1 Knapsack Blitz solver (make.fun program/v1, Python 3.13 stdlib only).

Reads the single batch file in /input/<id>.in and writes one answer per
case to /output/<id>.out.

Every case meets at least one of four bounds (see the kit RULES):
  (1) n * W <= 2,000,000          -> DP over capacities
  (2) n * total_value <= 2,000,000 -> DP over values
  (3) n <= 30                     -> meet in the middle
  (4) total usable weight <= W    -> everything fits, answer is the sum
(n counts usable items: weight <= W and value > 0.)

Both DPs are SWAR: the whole DP row lives in one big integer, one field
per capacity (resp. per value), fields stored in reverse order so the
transition is a right shift.  A parallel max/min over all fields takes a
handful of big-int ops executed in C, instead of a Python loop over cells:

    t   = (a | H) - b        # H = top bit of every field; no cross-field
                             # borrow since a, b < 2**(F-1) per field
    low = m - (m >> (F-1))   # m = t & H; low = all-ones in the low F-1
                             # bits exactly where a >= b, else 0
    max(a, b) = b + (t & low)   # t & low = a-b where a >= b, else 0
    min(a, b) = a - (t & low)

Field width F is chosen so every field value, including candidate
sums, stays below 2**(F-1).
"""

import os
from itertools import accumulate

# Pattern cache: (fields, F) -> (ONES, H).  Small cases repeat shapes a lot.
_PATTERNS = {}


def _patterns(fields, F):
    key = (fields, F)
    pat = _PATTERNS.get(key)
    if pat is None:
        # ONES = sum of 1 << (i*F) for i in range(fields), a geometric
        # series; H is its top-bit-per-field counterpart.
        ones = ((1 << (fields * F)) - 1) // ((1 << F) - 1)
        pat = (ones, ones << (F - 1))
        if len(_PATTERNS) < 512:
            _PATTERNS[key] = pat
    return pat


def _field_width(bound):
    """Smallest multiple-of-8 F with 2**(F-1) > bound (value DP, whose
    fields are later read back as whole bytes)."""
    F = bound.bit_length() + 1
    return max(8, (F + 7) & ~7)


def _exact_width(bound):
    """Smallest F with 2**(F-1) > bound (capacity DP)."""
    return max(2, bound.bit_length() + 1)


def _cap_dp(W, ws, vs, total_v):
    """Max value with total weight <= W.  Field f = W - capacity."""
    F = _exact_width(total_v)
    ones, high = _patterns(W + 1, F)
    dp = 0
    ones_le = {}  # w -> ONES with ones only in fields f <= W - w
    shift1 = F - 1
    for w, v in zip(ws, vs):
        s = w * F
        ole = ones_le.get(w)
        if ole is None:
            ole = ones >> s
            ones_le[w] = ole
        cand = (dp >> s) + v * ole
        t = (dp | high) - cand
        m = t & high
        dp = cand + (t & (m - (m >> shift1)))
    return dp & ((1 << F) - 1)


def _val_dp(W, ws, vs, total_v, max_w):
    """Min weight per exact value; answer is the largest value fitting W.

    Field f = total_v - value.  Unreachable fields hold INF = W + 1.
    """
    inf = W + 1
    F = _field_width(inf + max_w)
    ones, high = _patterns(total_v + 1, F)
    inf_ones = inf * ones
    # Field total_v is value 0 (weight 0); every other field starts at INF.
    dp = inf_ones - (inf << (total_v * F))
    ones_le = {}   # v -> ones in fields f <= total_v - v
    inf_hi = {}    # v -> INF in fields f > total_v - v, else 0
    shift1 = F - 1
    for w, v in zip(ws, vs):
        s = v * F
        ole = ones_le.get(v)
        if ole is None:
            ole = ones >> s
            ones_le[v] = ole
            inf_hi[v] = inf_ones ^ (inf_ones >> s)
        cand = ((dp >> s) + w * ole) | inf_hi[v]
        t = (dp | high) - cand
        m = t & high
        dp = dp - (t & (m - (m >> shift1)))
    # Scan fields from f=0 (value=total_v) upward for the first weight <= W.
    fb = F // 8
    raw = dp.to_bytes(fb * (total_v + 1), "little")
    if fb == 1:
        fields = raw
    elif fb == 2:
        from array import array

        fields = array("H")
        fields.frombytes(raw)
    elif fb == 4:
        from array import array

        fields = array("I")
        fields.frombytes(raw)
    elif fb == 8:
        from array import array

        fields = array("Q")
        fields.frombytes(raw)
    else:
        fields = [
            int.from_bytes(raw[i : i + fb], "little")
            for i in range(0, len(raw), fb)
        ]
    for f, weight in enumerate(fields):
        if weight <= W:
            return total_v - f
    return 0


def _pareto(subs, vb):
    """Nondominated (weight, value) pairs from encoded subsets, ascending."""
    subs.sort()
    mask = (1 << vb) - 1
    vals = [s & mask for s in subs]
    cum = list(accumulate(vals, max))
    return [
        (s >> vb, c)
        for s, c, p in zip(subs, cum, [-1] + cum)
        if c > p
    ]


def _mitm(W, ws, vs):
    """Meet in the middle.  A subset is one int: (weight << vb) | value,
    with vb wide enough that value sums never carry into the weight part.
    Subsets heavier than W are pruned while enumerating; each half is then
    reduced to its Pareto frontier and the halves are joined with a
    two-pointer sweep."""
    n = len(ws)
    h = n // 2
    halves = []
    for lo, hi in ((0, h), (h, n)):
        vb = max(1, sum(vs[lo:hi]).bit_length())
        subs = [0]
        limit = (W + 1) << vb
        for i in range(lo, hi):
            d = (ws[i] << vb) | vs[i]
            subs += [s + d for s in subs if s + d < limit]
        halves.append(_pareto(subs, vb))
    left, right = halves
    ans = 0
    p = len(left) - 1
    for rw, rv in right:  # rw ascending -> remaining capacity descending
        rem = W - rw
        while left[p][0] > rem:
            p -= 1
        cand = rv + left[p][1]
        if cand > ans:
            ans = cand
    return ans


def _pareto_dp(W, ws, vs):
    """Generic exact frontier DP; only a fallback if no bound applies."""
    frontier = [(0, 0)]  # (weight, value), both strictly increasing
    for w, v in zip(ws, vs):
        merged = []
        i = j = 0
        shifted = [(fw + w, fv + v) for fw, fv in frontier if fw + w <= W]
        best = -1
        while i < len(frontier) or j < len(shifted):
            if j == len(shifted) or (
                i < len(frontier) and frontier[i][0] <= shifted[j][0]
            ):
                fw, fv = frontier[i]
                i += 1
            else:
                fw, fv = shifted[j]
                j += 1
            if fv > best:
                best = fv
                if merged and merged[-1][0] == fw:
                    merged[-1] = (fw, fv)
                else:
                    merged.append((fw, fv))
        frontier = merged
    return frontier[-1][1]


def _prune_by_weight(W, ws, vs):
    """At most floor(W/w) items of weight w can ever be taken; keep the
    most valuable ones.  Turns e.g. 20,000 items at W=60 into <= ~281."""
    groups = {}
    for w, v in zip(ws, vs):
        groups.setdefault(w, []).append(v)
    nws, nvs = [], []
    for w, group in groups.items():
        keep = W // w
        if len(group) > keep:
            group.sort(reverse=True)
            del group[keep:]
        nws.extend([w] * len(group))
        nvs.extend(group)
    return nws, nvs


def _prune_by_value(W, ws, vs):
    """For equal values only the lightest items can matter: drop items
    past the largest count whose lightest weights still fit in W."""
    groups = {}
    for w, v in zip(ws, vs):
        groups.setdefault(v, []).append(w)
    nws, nvs = [], []
    for v, group in groups.items():
        group.sort()
        total = 0
        keep = 0
        for w in group:
            total += w
            if total > W:
                break
            keep += 1
        nws.extend(group[:keep])
        nvs.extend([v] * keep)
    return nws, nvs


def _solve_case(W, ws, vs, force=None):
    # ws/vs are the usable items (0 < weight <= W, value > 0), nonempty,
    # and their total weight exceeds W (the all-fit case is handled by
    # the caller).
    n = len(ws)
    total_v = sum(vs)
    max_w = max(ws)

    cap_ok = W <= 4_000_000
    val_ok = total_v <= 4_000_000
    mitm_ok = n <= 36
    if force is not None:
        method = force
    elif cap_ok or val_ok or mitm_ok:
        # Estimated work in comparable units: SWAR cost ~ items * fields
        # * field width; MITM ~ subsets with a much larger constant.
        best = None
        method = None
        if cap_ok:
            # Weight-group pruning can shrink n a lot when W is small.
            eff_n = n
            if n > 700 and W < n:
                eff_n = min(n, 4 * W)  # crude upper bound after pruning
            best = eff_n * (W + 1) * _exact_width(total_v)
            method = "cap"
        if val_ok:
            cost = n * (total_v + 1) * _field_width(W + 1 + max_w)
            if best is None or cost < best:
                best, method = cost, "val"
        if mitm_ok:
            cost = (1 << ((n + 1) // 2)) * 3000
            if best is None or cost < best:
                best, method = cost, "mitm"
    else:
        method = "pareto"

    if method == "cap":
        if n > 700 and W < n:
            ws, vs = _prune_by_weight(W, ws, vs)
            total_v = sum(vs)
        return _cap_dp(W, ws, vs, total_v)
    if method == "val":
        if n >= 200:
            ws, vs = _prune_by_value(W, ws, vs)
            total_v = sum(vs)
            max_w = max(ws)
        return _val_dp(W, ws, vs, total_v, max_w)
    if method == "mitm":
        return _mitm(W, ws, vs)
    return _pareto_dp(W, ws, vs)


def solve(data, force=None):
    """Batch bytes -> answer text, one maximum value per case."""
    nums = list(map(int, data.split()))
    if not nums:
        return ""
    t = nums[0]
    pos = 1
    out = []
    append = out.append
    for _ in range(t):
        n = nums[pos]
        W = nums[pos + 1]
        pos += 2
        if n == 0 or W == 0:
            pos += 2 * n
            append("0")
            continue
        seg = nums[pos : pos + 2 * n]
        pos += 2 * n
        ws = seg[0::2]
        vs = seg[1::2]
        if sum(ws) <= W:
            append(str(sum(vs)))
            continue
        if max(ws) > W or min(vs) == 0:
            pairs = [(w, v) for w, v in zip(ws, vs) if w <= W and v > 0]
            if not pairs:
                append("0")
                continue
            ws = [w for w, v in pairs]
            vs = [v for w, v in pairs]
            if sum(ws) <= W:
                append(str(sum(vs)))
                continue
        append(str(_solve_case(W, ws, vs, force)))
    return "\n".join(out) + "\n"


def main():
    names = sorted(os.listdir("/input"))
    name = names[0]
    with open(os.path.join("/input", name), "rb") as fh:
        data = fh.read()
    stem = name[:-3] if name.endswith(".in") else name
    os.makedirs("/output", exist_ok=True)
    with open(os.path.join("/output", stem + ".out"), "w") as fh:
        fh.write(solve(data))


if __name__ == "__main__":
    main()
