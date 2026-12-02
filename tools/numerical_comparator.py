METRICS = ["revenue", "net_income", "eps_diluted", "operating_income", "operating_margin"]

def _delta(a, b):
    if a is None or b is None:
        return None
    return b - a

def _pct_change(old, new):
    if old is None or new is None or old == 0:
        return None
    return (new - old) / abs(old)

def format_large_number(val, currency="USD"):
    if val is None:
        return "N/A"
    symbol = "$" if currency == "USD" else ""
    sign = "-" if val < 0 else ""
    abs_val = abs(val)
    if abs_val >= 1e12:
        return f"{sign}{symbol}{abs_val / 1e12:.2f}T"
    if abs_val >= 1e9:
        return f"{sign}{symbol}{abs_val / 1e9:.2f}B"
    if abs_val >= 1e6:
        return f"{sign}{symbol}{abs_val / 1e6:.2f}M"
    return f"{sign}{symbol}{abs_val:,.0f}"

def _fmt(metric, val, currency="USD"):
    if val is None:
        return "N/A"
    if metric == "operating_margin":
        return f"{val:.1%}"
    if metric == "eps_diluted":
        return f"${val:.2f}"
    return format_large_number(val, currency)

def _fmt_delta(metric, delta, currency="USD"):
    if delta is None:
        return "N/A"
    if metric == "operating_margin":
        return f"{delta:+.1%}"
    if metric == "eps_diluted":
        return ("+" if delta >= 0 else "-") + f"${abs(delta):.2f}"
    if delta >= 0:
        return "+" + format_large_number(delta, currency)
    return "-" + format_large_number(abs(delta), currency)

def _build_summary(rows, label_a, label_b):
    lines = [f"KPI Comparison - {label_a} vs {label_b}", "-" * 72]
    lines.append(f"{'Metric':<22} {label_a:>18} {label_b:>18} {'Delta':>12} {'% Chg':>8}")
    lines.append("-" * 72)
    for r in rows:
        name = r["metric"].replace("_", " ").title()
        lines.append(f"{name:<22} {r['value_a_fmt']:>18} {r['value_b_fmt']:>18} {r['delta_fmt']:>12} {r['pct_change_fmt']:>8}")
    lines.append("-" * 72)
    return "\n".join(lines)

def compare_kpis(kpis_a, kpis_b, label_a, label_b):
    currency = kpis_a.get("currency", "USD")
    rows = []
    for metric in METRICS:
        val_a = kpis_a.get(metric)
        val_b = kpis_b.get(metric)
        delta = _delta(val_a, val_b)
        pct = _pct_change(val_a, val_b)
        rows.append({
            "metric": metric,
            "value_a_fmt": _fmt(metric, val_a, currency),
            "value_b_fmt": _fmt(metric, val_b, currency),
            "delta_fmt": _fmt_delta(metric, delta, currency),
            "pct_change_fmt": f"{pct:+.1%}" if pct is not None else "N/A",
        })
    return {"label_a": label_a, "label_b": label_b, "rows": rows, "summary_text": _build_summary(rows, label_a, label_b)}
