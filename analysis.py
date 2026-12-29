"""Reproducible analysis of student job-board applications (Jul-Sep 2026)."""

import csv
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

RAW_PATH = Path("job-board-applications.csv")
CLEAN_PATH = Path("cleaned-job-board-applications.csv")
CHART_PATH = Path("chart.svg")


def load_and_clean(path: Path) -> tuple[list[dict], dict]:
    """Load raw CSV, fix data quality issues, and return cleaned rows + audit stats."""
    with path.open(newline="", encoding="utf-8") as f:
        raw_rows = list(csv.DictReader(f))

    seen = set()
    duplicate_ids = []
    work_mode_fixed = 0
    missing_source_fixed = 0
    cleaned = []

    for row in raw_rows:
        key = tuple(row.items())
        if key in seen:
            duplicate_ids.append(row["application_id"])
            continue
        seen.add(key)

        r = dict(row)
        raw_wm = r["work_mode"].strip()
        norm_wm = raw_wm.lower().replace("-", "_")
        if norm_wm != raw_wm:
            work_mode_fixed += 1
        r["work_mode"] = norm_wm

        if not r["source"].strip():
            r["source"] = "unknown"
            missing_source_fixed += 1

        r["stipend"] = int(r["stipend_inr_month"])
        r["steps"] = int(r["steps_done"])
        r["days"] = int(r["days_to_first_reply"]) if r["days_to_first_reply"] != "" else None
        cleaned.append(r)

    audit = {
        "raw_rows": len(raw_rows),
        "clean_rows": len(cleaned),
        "exact_duplicates_removed": len(duplicate_ids),
        "duplicate_ids": duplicate_ids,
        "work_mode_normalized": work_mode_fixed,
        "missing_source_filled": missing_source_fixed,
    }
    return cleaned, audit


def save_cleaned_csv(rows: list[dict], path: Path) -> None:
    """Write cleaned dataset (original schema) to CSV."""
    fieldnames = [
        "application_id",
        "applied_on",
        "role_category",
        "work_mode",
        "stipend_inr_month",
        "source",
        "steps_done",
        "shortlisted",
        "interviewed",
        "hired",
        "days_to_first_reply",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r[k] for k in fieldnames})


def iqr(values: list[int]) -> tuple[float, float]:
    """Return (Q1, Q3) using inclusive median-split quartiles."""
    s = sorted(values)
    mid = len(s) // 2
    lower = s[:mid]
    upper = s[mid:] if len(s) % 2 == 0 else s[mid + 1 :]
    return statistics.median(lower), statistics.median(upper)


def analyze(rows: list[dict]) -> dict:
    """Compute answers for all three business questions."""
    # Q1: Hires per 100 applications by source (overall and by role_category)
    known_sources = ["referral", "email", "search", "college", "social"]
    all_sources = known_sources + ["unknown"]
    roles = sorted({r["role_category"] for r in rows})

    q1_overall = {}
    for s in all_sources:
        grp = [r for r in rows if r["source"] == s]
        hires = sum(1 for r in grp if r["hired"] == "yes")
        q1_overall[s] = {
            "hires": hires,
            "apps": len(grp),
            "rate": (hires / len(grp) * 100) if grp else 0.0,
        }

    q1_by_role = {}
    for role in roles:
        q1_by_role[role] = {}
        for s in known_sources:
            grp = [r for r in rows if r["role_category"] == role and r["source"] == s]
            hires = sum(1 for r in grp if r["hired"] == "yes")
            q1_by_role[role][s] = {
                "hires": hires,
                "apps": len(grp),
                "rate": (hires / len(grp) * 100) if grp else None,
            }

    # Q2: Shortlist rate for steps_done == 4 vs < 4
    s4 = [r for r in rows if r["steps"] == 4]
    slt4 = [r for r in rows if r["steps"] < 4]
    sh4 = sum(1 for r in s4 if r["shortlisted"] == "yes")
    shlt4 = sum(1 for r in slt4 if r["shortlisted"] == "yes")
    rate4 = sh4 / len(s4) * 100
    ratelt4 = shlt4 / len(slt4) * 100

    # Q3: Paid vs Unpaid reply speed and no-reply share
    q3 = {}
    for label, pred in [("paid", lambda r: r["stipend"] > 0), ("unpaid", lambda r: r["stipend"] == 0)]:
        grp = [r for r in rows if pred(r)]
        replied = [r["days"] for r in grp if r["days"] is not None]
        no_reply = sum(1 for r in grp if r["days"] is None)
        q1_val, q3_val = iqr(replied)
        q3[label] = {
            "n": len(grp),
            "replied": len(replied),
            "no_reply": no_reply,
            "no_reply_pct": no_reply / len(grp) * 100,
            "mean_days": statistics.mean(replied),
            "median_days": statistics.median(replied),
            "iqr": (q1_val, q3_val),
        }

    # Extra sanity checks for untrustworthy patterns
    incomplete_shortlisted = sum(1 for r in rows if r["steps"] < 4 and r["shortlisted"] == "yes")
    incomplete_hired = sum(1 for r in rows if r["steps"] < 4 and r["hired"] == "yes")
    zero_step_hired = sum(1 for r in rows if r["steps"] == 0 and r["hired"] == "yes")

    return {
        "q1_overall": q1_overall,
        "q1_by_role": q1_by_role,
        "roles": roles,
        "known_sources": known_sources,
        "q2": {
            "full_shortlisted": sh4,
            "full_total": len(s4),
            "full_rate": rate4,
            "incomplete_shortlisted": shlt4,
            "incomplete_total": len(slt4),
            "incomplete_rate": ratelt4,
            "diff_pp": rate4 - ratelt4,
            "ratio": rate4 / ratelt4,
        },
        "q3": q3,
        "checks": {
            "incomplete_shortlisted": incomplete_shortlisted,
            "incomplete_hired": incomplete_hired,
            "zero_step_hired": zero_step_hired,
        },
    }


def _mix_hex(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> str:
    t = max(0.0, min(1.0, t))
    r = round(c1[0] + (c2[0] - c1[0]) * t)
    g = round(c1[1] + (c2[1] - c1[1]) * t)
    b = round(c1[2] + (c2[2] - c1[2]) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


def generate_chart(results: dict, path: Path) -> None:
    """Create a two-panel SVG chart answering Q1 (overall + by role category)."""
    width, height = 1040, 480
    sources = results["known_sources"]
    roles = results["roles"]

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" font-family="Segoe UI, Arial, sans-serif">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        '<text x="36" y="38" font-size="20" font-weight="700" fill="#111827">Referrals Lead Overall Hires per 100 Applications, but Not in Every Role</text>',
        '<text x="36" y="60" font-size="13" fill="#4b5563">Student job board applications (Jul–Sep 2026, n = 1,185 with known source; 15 unknown-source rows had 0 hires)</text>',
        # Left panel: Overall bar chart
        '<text x="36" y="102" font-size="14" font-weight="700" fill="#1f2937">1. Overall Hires per 100 Applications</text>',
    ]

    bar_x0 = 115
    bar_max_w = 240
    max_rate = 12.0
    y_start = 130
    row_h = 52

    for idx, src in enumerate(sources):
        d = results["q1_overall"][src]
        y = y_start + idx * row_h
        w = (d["rate"] / max_rate) * bar_max_w
        fill = "#1d4ed8" if src == "referral" else "#60a5fa" if src == "email" else "#9ca3af"
        lines.append(f'<text x="{bar_x0 - 10}" y="{y + 20}" text-anchor="end" font-size="13" font-weight="600" fill="#1f2937">{src.capitalize()}</text>')
        lines.append(f'<rect x="{bar_x0}" y="{y + 4}" width="{w:.1f}" height="24" rx="4" fill="{fill}"/>')
        lines.append(f'<text x="{bar_x0 + w + 8:.1f}" y="{y + 21}" font-size="12" font-weight="600" fill="#111827">{d["rate"]:.1f} ({d["hires"]}/{d["apps"]})</text>')

    # Divider
    lines.append('<line x1="470" y1="88" x2="470" y2="430" stroke="#e5e7eb" stroke-width="1.5"/>')

    # Right panel: Heatmap by Role Category x Source
    lines.append('<text x="500" y="102" font-size="14" font-weight="700" fill="#1f2937">2. Hires per 100 Apps by Role Category (with hires/apps)</text>')
    hx0 = 595
    cell_w = 80
    cell_h = 44
    hy0 = 140

    for c_idx, src in enumerate(sources):
        cx = hx0 + c_idx * cell_w + cell_w / 2
        lines.append(f'<text x="{cx}" y="{hy0 - 12}" text-anchor="middle" font-size="12" font-weight="600" fill="#374151">{src.capitalize()}</text>')

    low_rgb = (243, 244, 246)
    high_rgb = (29, 78, 216)

    for r_idx, role in enumerate(roles):
        ry = hy0 + r_idx * cell_h
        lines.append(f'<text x="{hx0 - 12}" y="{ry + 27}" text-anchor="end" font-size="13" font-weight="600" fill="#1f2937">{role}</text>')
        row_rates = [results["q1_by_role"][role][s]["rate"] or 0.0 for s in sources]
        row_max = max(row_rates) if row_rates else 0.0
        for c_idx, src in enumerate(sources):
            cell = results["q1_by_role"][role][src]
            rate = cell["rate"] or 0.0
            cx = hx0 + c_idx * cell_w
            t = min(rate / 23.1, 1.0)
            bg = _mix_hex(low_rgb, high_rgb, t)
            txt_col = "#ffffff" if t > 0.48 else "#111827"
            is_winner = rate > 0 and math.isclose(rate, row_max, rel_tol=1e-9)
            stroke = "#111827" if is_winner else "#ffffff"
            sw = "2" if is_winner else "1.5"
            lines.append(f'<rect x="{cx + 2}" y="{ry + 2}" width="{cell_w - 4}" height="{cell_h - 4}" rx="4" fill="{bg}" stroke="{stroke}" stroke-width="{sw}"/>')
            lines.append(f'<text x="{cx + cell_w / 2}" y="{ry + 20}" text-anchor="middle" font-size="12" font-weight="700" fill="{txt_col}">{rate:.1f}</text>')
            lines.append(f'<text x="{cx + cell_w / 2}" y="{ry + 34}" text-anchor="middle" font-size="10" fill="{txt_col}">({cell["hires"]}/{cell["apps"]})</text>')

    lines.append('<text x="500" y="426" font-size="11" fill="#4b5563">Dark outline marks the highest-rate source in each role. Small cells (e.g., Finance, n = 8–34) have wide uncertainty.</text>')
    lines.append('<text x="36" y="458" font-size="11" fill="#6b7280">Source: Cleaned job-board-applications.csv (6 exact duplicates removed; work_mode standardized; blank sources labeled unknown).</text>')
    lines.append("</svg>")

    path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    rows, audit = load_and_clean(RAW_PATH)
    save_cleaned_csv(rows, CLEAN_PATH)
    results = analyze(rows)
    generate_chart(results, CHART_PATH)

    print("=== DATA CLEANING SUMMARY ===")
    for k, v in audit.items():
        print(f"  {k}: {v}")

    print("\n=== Q1: HIRES PER 100 APPLICATIONS BY SOURCE ===")
    for s, d in results["q1_overall"].items():
        print(f"  {s:10s}: {d['rate']:5.2f} per 100 ({d['hires']}/{d['apps']})")

    print("\n=== Q1 BY ROLE CATEGORY ===")
    for role in results["roles"]:
        best_src = max(results["known_sources"], key=lambda s: results["q1_by_role"][role][s]["rate"] or -1)
        best = results["q1_by_role"][role][best_src]
        parts = [f"{s}={results['q1_by_role'][role][s]['rate']:.1f} ({results['q1_by_role'][role][s]['hires']}/{results['q1_by_role'][role][s]['apps']})" for s in results["known_sources"]]
        print(f"  {role:11s} -> winner: {best_src} ({best['rate']:.1f}) | " + ", ".join(parts))

    q2 = results["q2"]
    print("\n=== Q2: SHORTLIST RATE BY APPLICATION COMPLETION ===")
    print(f"  4 steps   : {q2['full_rate']:.2f}% ({q2['full_shortlisted']}/{q2['full_total']})")
    print(f"  <4 steps  : {q2['incomplete_rate']:.2f}% ({q2['incomplete_shortlisted']}/{q2['incomplete_total']})")
    print(f"  Difference: +{q2['diff_pp']:.2f} percentage points ({q2['ratio']:.2f}x)")

    print("\n=== Q3: REPLY SPEED & NO-REPLY SHARE (PAID VS UNPAID) ===")
    for label in ["paid", "unpaid"]:
        d = results["q3"][label]
        print(
            f"  {label:6s}: n={d['n']}, no_reply={d['no_reply']} ({d['no_reply_pct']:.2f}%), "
            f"mean={d['mean_days']:.2f}d, median={d['median_days']:.1f}d (IQR {d['iqr'][0]:.1f}-{d['iqr'][1]:.1f}d)"
        )

    print("\n=== SANITY CHECKS ===")
    for k, v in results["checks"].items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
