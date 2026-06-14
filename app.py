from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen
from pathlib import Path
import csv
import io
import json
import mimetypes
import time

from data import REITS, Reit


QUOTE_CACHE: dict[str, object] = {"fetched_at": 0, "quotes": {}, "error": ""}
QUOTE_CACHE_SECONDS = 300


def fetch_live_quotes() -> tuple[dict[str, dict[str, float | int]], str]:
    now = time.time()
    if now - float(QUOTE_CACHE["fetched_at"]) < QUOTE_CACHE_SECONDS:
        return QUOTE_CACHE["quotes"], QUOTE_CACHE["error"]  # type: ignore[return-value]

    quotes = {}
    errors = []
    try:
        for reit in REITS:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{reit.quote_symbol}?range=5d&interval=1d"
            request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            try:
                with urlopen(request, timeout=5) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                result = payload.get("chart", {}).get("result", [{}])[0]
                meta = result.get("meta", {})
                candle = result.get("indicators", {}).get("quote", [{}])[0]
                closes = [value for value in candle.get("close", []) if value is not None]
                volumes = [value for value in candle.get("volume", []) if value is not None]
                price = meta.get("regularMarketPrice") or (closes[-1] if closes else None)
                previous_close = meta.get("previousClose") or meta.get("chartPreviousClose") or (closes[-2] if len(closes) > 1 else None)
                daily_change = None
                if price and previous_close:
                    daily_change = ((price - previous_close) / previous_close) * 100
                quotes[reit.quote_symbol] = {
                    "price": price,
                    "previous_close": previous_close,
                    "daily_change": daily_change,
                    "week_52_high": meta.get("fiftyTwoWeekHigh"),
                    "week_52_low": meta.get("fiftyTwoWeekLow"),
                    "volume_lakh": (volumes[-1] if volumes else 0) / 100000,
                    "market_cap": None,
                }
            except Exception as exc:
                errors.append(f"{reit.quote_symbol}: {exc}")
        if not quotes:
            raise RuntimeError("; ".join(errors) or "No live quotes returned")
        error = "; ".join(errors)
        QUOTE_CACHE.update({"fetched_at": now, "quotes": quotes, "error": error})
        return quotes, error
    except Exception as exc:
        QUOTE_CACHE.update({"fetched_at": now, "quotes": {}, "error": str(exc)})
        return {}, str(exc)


def live_value(reit: Reit, quotes: dict[str, dict[str, float | int]], field_name: str, fallback: float | int) -> float | int:
    value = quotes.get(reit.quote_symbol, {}).get(field_name)
    return fallback if value in (None, 0) else value


def live_market_cap_cr(reit: Reit, quotes: dict[str, dict[str, float | int]]) -> int:
    market_cap = quotes.get(reit.quote_symbol, {}).get("market_cap")
    if not market_cap:
        return reit.market_cap
    return int(float(market_cap) / 10_000_000)


def reit_payload(reit: Reit, quotes: dict[str, dict[str, float | int]]) -> dict[str, object]:
    price = live_value(reit, quotes, "price", reit.price)
    return {
        "id": reit.id,
        "name": reit.name,
        "ticker": reit.ticker,
        "quote_symbol": reit.quote_symbol,
        "sector": reit.sector,
        "sponsor": reit.sponsor,
        "price": price,
        "market_cap_cr": live_market_cap_cr(reit, quotes),
        "distribution_yield": reit.distribution_yield,
        "distribution_per_unit": reit.distribution,
        "nav_per_unit": reit.nav,
        "price_to_nav": price / reit.nav,
        "occupancy": reit.occupancy,
        "leverage": reit.leverage,
        "area_msf": reit.area,
        "wale": reit.wale,
        "gav_cr": reit.gav,
        "ndcf_cr": reit.ndcf,
        "top_tenants": [name for name, _ in reit.tenants],
        "assets": [{"name": name, "city": city, "size": size, "type": kind} for name, city, size, kind in reit.assets],
        "filings": [{"title": title, "type": kind, "date": date} for title, kind, date in reit.filings],
    }


def json_response(data: object) -> bytes:
    return json.dumps(data, indent=2).encode("utf-8")


def csv_response(rows: list[dict[str, object]], fieldnames: list[str]) -> bytes:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
PAGES = [
    ("overview", "Overview"),
    ("screener", "Screener"),
    ("signals", "Signals"),
    ("portfolio", "Portfolio"),
    ("compare", "Compare All"),
    ("assets", "All Assets"),
    ("filings", "Filings"),
]
PAGE_LABELS = dict(PAGES)
PAGE_ALIASES = {
    "": "overview",
    "fillings": "filings",
    "compare-all": "compare",
    "all-assets": "assets",
}



def money(value: float) -> str:
    return f"₹{value:,.0f}"


def crore(value: int) -> str:
    return f"₹{value:,.0f} cr"


def pct(value: float) -> str:
    return f"{value:.1f}%"


def whole_pct(value: float) -> str:
    return f"{value:.0f}%"


def multiple(value: float) -> str:
    return f"{value:.2f}x"


def plain(value: object) -> str:
    return str(value)


def clamp(value: float, low: float = 0, high: float = 100) -> float:
    return max(low, min(high, value))


def score_reit(reit: Reit, quotes: dict[str, dict[str, float | int]]) -> dict[str, float]:
    price = float(live_value(reit, quotes, "price", reit.price))
    price_to_nav = price / reit.nav
    dividend = clamp((reit.distribution_yield / 8) * 45 + ((100 - reit.payout_ratio) / 20) * 20 + (reit.rent_collection / 100) * 20 + (reit.occupancy / 100) * 15)
    valuation = clamp((1.15 - price_to_nav) / 0.35 * 45 + (reit.cap_rate / 9) * 30 + (reit.distribution_yield / 8) * 25)
    debt = clamp((40 - reit.leverage) / 25 * 45 + (0.7 - reit.debt_to_equity) / 0.5 * 25 + (reit.interest_coverage / 7) * 30)
    occupancy = clamp((reit.occupancy / 100) * 45 + (reit.wale / 7) * 30 + (reit.rent_collection / 100) * 25)
    lease = clamp((55 - reit.lease_expiry_3y) / 35 * 50 + (35 - reit.tenant_concentration) / 25 * 30 + (reit.wale / 7) * 20)
    overall = (dividend + valuation + debt + occupancy + lease) / 5
    return {
        "overall": overall,
        "dividend": dividend,
        "valuation": valuation,
        "debt": debt,
        "occupancy": occupancy,
        "lease": lease,
    }


def score_label(score: float) -> str:
    if score >= 80:
        return "Strong"
    if score >= 65:
        return "Healthy"
    if score >= 50:
        return "Watch"
    return "Risky"


def render_scorecards(quotes: dict[str, dict[str, float | int]], selected: Reit) -> str:
    cards = []
    for reit in REITS:
        scores = score_reit(reit, quotes)
        cards.append(
            f"""
            <article class="score-card {'selected-score' if reit.id == selected.id else ''}">
              <div class="score-top"><div><p class="eyebrow">{reit.ticker}</p><h4>{escape(reit.name)}</h4></div><strong>{scores['overall']:.0f}</strong></div>
              <span class="score-label">{score_label(scores['overall'])}</span>
              <div class="score-bars">
                <div><span>Dividend safety</span><i style="width:{scores['dividend']:.0f}%"></i></div>
                <div><span>Valuation</span><i style="width:{scores['valuation']:.0f}%"></i></div>
                <div><span>Debt resilience</span><i style="width:{scores['debt']:.0f}%"></i></div>
                <div><span>Occupancy quality</span><i style="width:{scores['occupancy']:.0f}%"></i></div>
                <div><span>Lease risk</span><i style="width:{scores['lease']:.0f}%"></i></div>
              </div>
            </article>
            """
        )
    return "".join(cards)


def render_signal_charts(quotes: dict[str, dict[str, float | int]]) -> str:
    metrics = [
        ("Distribution yield", lambda reit: reit.distribution_yield, "%", "higher income signal"),
        ("Occupancy", lambda reit: reit.occupancy, "%", "portfolio utilization"),
        ("Leverage", lambda reit: reit.leverage, "%", "lower is cleaner"),
        ("Price / NAV", lambda reit: float(live_value(reit, quotes, "price", reit.price)) / reit.nav, "x", "valuation discount view"),
    ]
    charts = []
    for title, getter, suffix, subtitle in metrics:
        values = [getter(reit) for reit in REITS]
        max_value = max(values) or 1
        rows = []
        for reit, value in zip(REITS, values):
            width = max(4, value / max_value * 100)
            display = f"{value:.2f}{suffix}" if suffix == "x" else f"{value:.1f}{suffix}"
            rows.append(f'<div class="signal-row"><span>{reit.ticker}</span><div><i style="width:{width:.0f}%"></i></div><strong>{display}</strong></div>')
        charts.append(f'<article class="signal-card"><div><p class="eyebrow">{escape(subtitle)}</p><h4>{escape(title)}</h4></div>{"".join(rows)}</article>')
    return "".join(charts)


GROUP_TABS = {
    "Basic information": ("market", "Market"),
    "Market performance": ("market", "Market"),
    "Distribution metrics": ("dividend", "Dividend"),
    "Financial metrics": ("financials", "Financials"),
    "Portfolio metrics": ("portfolio", "Portfolio"),
    "Tenant analytics": ("tenants", "Tenants"),
    "Valuation metrics": ("valuation", "Valuation"),
    "Risk indicators": ("risk", "Risk"),
    "ESG metrics": ("esg", "ESG"),
}

TAB_ORDER = [
    ("market", "Market"),
    ("dividend", "Dividend"),
    ("financials", "Financials"),
    ("portfolio", "Portfolio"),
    ("tenants", "Tenants"),
    ("valuation", "Valuation"),
    ("risk", "Risk"),
    ("esg", "ESG"),
]

METRIC_NOTES = {
    "AFFO": "Adjusted funds from operations. A cleaner cash-flow view after maintenance capex and recurring adjustments.",
    "Cap rate": "Net operating income divided by asset value. It is a quick yield view for the underlying real estate.",
    "Debt-to-equity": "Debt compared with equity. Lower usually means the balance sheet is less stretched.",
    "FFO": "Funds from operations. A REIT cash earnings measure that adjusts accounting depreciation.",
    "Gross asset value": "Total value of the property portfolio before subtracting debt.",
    "Interest coverage": "How many times operating earnings cover interest cost. Higher is safer.",
    "Leverage": "Borrowings as a share of asset value. Lower usually leaves more room in a downturn.",
    "NAV per unit": "Net asset value per unit after subtracting liabilities from asset value.",
    "NDCF": "Net distributable cash flow. Cash available for distribution to unit holders.",
    "NOI": "Net operating income from properties before corporate-level costs.",
    "Occupancy": "Share of leasable area that is committed or occupied.",
    "Payout ratio": "Share of distributable cash paid out. Lower can mean more buffer.",
    "Price-to-FFO": "Market price compared with funds from operations. Lower can indicate cheaper valuation.",
    "Price-to-NAV": "Market price compared with net asset value. Below 1.0x suggests a discount to NAV.",
    "Tenant concentration": "How much rental income depends on the largest tenants. Lower is more diversified.",
    "Total leasable area": "Portfolio size measured in million square feet.",
    "WALE": "Weighted average lease expiry. Higher means leases run longer on average.",
}

DIRECTION_NOTES = {
    "higher": "Higher is stronger for this metric.",
    "lower": "Lower is stronger for this metric.",
}


def comparison_sections(quotes: dict[str, dict[str, float | int]]) -> list[tuple[str, list[tuple[str, object, object, str | None]]]]:
    return [
        (
            "Basic information",
            [
                ("REIT type", lambda reit: reit.reit_type, plain, None),
                ("Live quote symbol", lambda reit: reit.quote_symbol, plain, None),
                ("Sponsor / manager", lambda reit: reit.sponsor, plain, None),
                ("Exchange", lambda reit: reit.exchange, plain, None),
                ("Listing date", lambda reit: reit.listing_date, plain, None),
                ("Market cap", lambda reit: live_market_cap_cr(reit, quotes), crore, "higher"),
            ],
        ),
        (
            "Market performance",
            [
                ("Current price", lambda reit: live_value(reit, quotes, "price", reit.price), money, None),
                ("Previous close", lambda reit: live_value(reit, quotes, "previous_close", reit.previous_close), money, None),
                ("Daily change", lambda reit: live_value(reit, quotes, "daily_change", reit.daily_change), pct, "higher"),
                ("52-week high", lambda reit: live_value(reit, quotes, "week_52_high", reit.week_52_high), money, None),
                ("52-week low", lambda reit: live_value(reit, quotes, "week_52_low", reit.week_52_low), money, None),
                ("Trading volume", lambda reit: live_value(reit, quotes, "volume_lakh", reit.volume_lakh), lambda value: f"{value:.1f} lakh", "higher"),
                ("1Y total return", lambda reit: reit.total_return_1y, pct, "higher"),
            ],
        ),
        (
            "Distribution metrics",
            [
                ("Distribution yield", lambda reit: reit.distribution_yield, pct, "higher"),
                ("Distribution per unit", lambda reit: reit.distribution, money, "higher"),
                ("Frequency", lambda reit: reit.dividend_frequency, plain, None),
                ("Payout ratio", lambda reit: reit.payout_ratio, whole_pct, "lower"),
                ("Next distribution date", lambda reit: reit.next_distribution_date, plain, None),
            ],
        ),
        (
            "Financial metrics",
            [
                ("Revenue", lambda reit: reit.revenue, crore, "higher"),
                ("NOI", lambda reit: reit.noi, crore, "higher"),
                ("EBITDA", lambda reit: reit.ebitda, crore, "higher"),
                ("FFO", lambda reit: reit.ffo, crore, "higher"),
                ("AFFO", lambda reit: reit.affo, crore, "higher"),
                ("NDCF", lambda reit: reit.ndcf, crore, "higher"),
                ("Net income", lambda reit: reit.net_income, crore, "higher"),
                ("Operating cash flow", lambda reit: reit.cash_flow, crore, "higher"),
                ("Debt-to-equity", lambda reit: reit.debt_to_equity, multiple, "lower"),
                ("Interest coverage", lambda reit: reit.interest_coverage, multiple, "higher"),
            ],
        ),
        (
            "Portfolio metrics",
            [
                ("Number of properties", lambda reit: reit.property_count, plain, "higher"),
                ("Total leasable area", lambda reit: reit.area, lambda value: f"{value:.1f} msf", "higher"),
                ("Gross asset value", lambda reit: reit.gav, crore, "higher"),
                ("Occupancy", lambda reit: reit.occupancy, whole_pct, "higher"),
                ("WALE", lambda reit: reit.wale, lambda value: f"{value:.1f} years", "higher"),
                ("City exposure", lambda reit: reit.city_exposure, plain, None),
                ("Sector exposure", lambda reit: reit.sector_exposure, plain, None),
                ("Top property", lambda reit: reit.top_property, plain, None),
            ],
        ),
        (
            "Tenant analytics",
            [
                ("Top tenants", lambda reit: ", ".join(name for name, _ in reit.tenants), plain, None),
                ("Tenant concentration", lambda reit: reit.tenant_concentration, whole_pct, "lower"),
                ("Lease expiry in 3Y", lambda reit: reit.lease_expiry_3y, whole_pct, "lower"),
                ("Tenant industry mix", lambda reit: reit.tenant_industry_mix, plain, None),
                ("Rent collection", lambda reit: reit.rent_collection, whole_pct, "higher"),
            ],
        ),
        (
            "Valuation metrics",
            [
                ("NAV per unit", lambda reit: reit.nav, money, "higher"),
                ("Price-to-NAV", lambda reit: live_value(reit, quotes, "price", reit.price) / reit.nav, multiple, "lower"),
                ("Price-to-FFO", lambda reit: reit.price_to_ffo, multiple, "lower"),
                ("Enterprise value", lambda reit: reit.enterprise_value, crore, None),
                ("Cap rate", lambda reit: reit.cap_rate, pct, "higher"),
            ],
        ),
        (
            "Risk indicators",
            [
                ("Vacancy risk", lambda reit: reit.vacancy_risk, plain, None),
                ("Leverage", lambda reit: reit.leverage, whole_pct, "lower"),
                ("Debt maturity profile", lambda reit: reit.debt_maturity, plain, None),
                ("Interest rate sensitivity", lambda reit: reit.interest_rate_sensitivity, plain, None),
                ("Geographic concentration risk", lambda reit: reit.geographic_risk, plain, None),
                ("Lease expiry risk", lambda reit: reit.lease_expiry_risk, plain, None),
            ],
        ),
        (
            "ESG metrics",
            [
                ("Green certification", lambda reit: reit.green_certification, plain, None),
                ("ESG rating", lambda reit: reit.esg_rating, plain, None),
                ("Energy intensity", lambda reit: reit.energy_intensity, plain, None),
                ("Carbon intensity", lambda reit: reit.carbon_intensity, plain, None),
            ],
        ),
    ]


def render_metric_label(label: str, best_direction: str | None) -> str:
    note = METRIC_NOTES.get(label)
    info = f'<span class="info-dot" title="{escape(note)}">i</span>' if note else ""
    direction = f'<small>{escape(DIRECTION_NOTES[best_direction])}</small>' if best_direction in DIRECTION_NOTES else ""
    return f'<span class="metric-name">{escape(label)}{info}</span>{direction}'


def render_comparison_matrix(quotes: dict[str, dict[str, float | int]], compared_reits: list[Reit]) -> str:
    header = "<tr><th>Parameter</th>" + "".join(f"<th>{reit.ticker}</th>" for reit in compared_reits) + "</tr>"
    grouped: dict[str, list[str]] = {tab_id: [] for tab_id, _ in TAB_ORDER}
    for group, rows in comparison_sections(quotes):
        tab_id, _ = GROUP_TABS[group]
        grouped[tab_id].append(f'<tr class="group"><td colspan="{len(compared_reits) + 1}">{escape(group)}</td></tr>')
        for label, getter, formatter, best_direction in rows:
            raw_values = [getter(reit) for reit in compared_reits]
            best_value = None
            weak_value = None
            if best_direction == "higher":
                best_value = max(raw_values)
                weak_value = min(raw_values)
            elif best_direction == "lower":
                best_value = min(raw_values)
                weak_value = max(raw_values)
            cells = []
            for value in raw_values:
                classes = []
                if best_value is not None and value == best_value:
                    classes.append("best")
                elif weak_value is not None and value == weak_value and weak_value != best_value:
                    classes.append("weak")
                class_name = f' class="{" ".join(classes)}"' if classes else ""
                cells.append(f"<td{class_name}>{escape(formatter(value))}</td>")
            grouped[tab_id].append(f'<tr><td class="param">{render_metric_label(label, best_direction)}</td>{"".join(cells)}</tr>')

    tabs = "".join(
        f'<button class="compare-tab {"active" if index == 0 else ""}" type="button" data-compare-tab="{tab_id}">{escape(label)}</button>'
        for index, (tab_id, label) in enumerate(TAB_ORDER)
    )
    panels = []
    for index, (tab_id, label) in enumerate(TAB_ORDER):
        rows = "".join(grouped[tab_id])
        panels.append(
            f"""
            <section class="compare-panel" data-compare-panel="{tab_id}" {"hidden" if index else ""}>
              <div class="matrix-wrap"><table class="matrix"><thead>{header}</thead><tbody>{rows}</tbody></table></div>
            </section>
            """
        )
    legend = """
      <div class="compare-legend">
        <span><i class="legend-best"></i>Best value among selected REITs</span>
        <span><i class="legend-weak"></i>Weakest value among selected REITs</span>
      </div>
    """
    return f'<div class="compare-tabs">{tabs}</div>{legend}{"".join(panels)}'


def render_compare_score_summary(quotes: dict[str, dict[str, float | int]], compared_reits: list[Reit]) -> str:
    cards = []
    for reit in compared_reits:
        scores = score_reit(reit, quotes)
        risk_score = (scores["debt"] + scores["lease"]) / 2
        metrics = [
            ("Income", scores["dividend"]),
            ("Risk", risk_score),
            ("Valuation", scores["valuation"]),
            ("Portfolio", scores["occupancy"]),
        ]
        bars = "".join(
            f'<div><span>{label}</span><i style="width:{value:.0f}%"></i><strong>{value:.0f}</strong></div>'
            for label, value in metrics
        )
        cards.append(
            f"""
            <article class="compare-score-card">
              <div class="score-top"><div><p class="eyebrow">{reit.ticker}</p><h4>{escape(reit.name)}</h4></div><strong>{scores["overall"]:.0f}</strong></div>
              <span class="score-label">{score_label(scores["overall"])}</span>
              <div class="compare-score-bars">{bars}</div>
            </article>
            """
        )
    return f'<div class="compare-score-grid">{"".join(cards)}</div>'


def current_page(path: str) -> str:
    route = urlparse(path).path.strip("/")
    route = PAGE_ALIASES.get(route, route)
    return route if route in PAGE_LABELS else "overview"


def ids_from_param(value: str, fallback: list[str]) -> list[str]:
    valid_ids = {reit.id for reit in REITS}
    ids = [item for item in value.split(",") if item in valid_ids]
    return ids or fallback


def request_state(path: str) -> dict[str, str]:
    raw_params = parse_qs(urlparse(path).query)
    params = {key: values[0] for key, values in raw_params.items()}
    compare_values = raw_params.get("compare_id", [])
    compare = ",".join(ids_from_param(",".join(compare_values), [reit.id for reit in REITS])) if compare_values else ",".join(ids_from_param(params.get("compare", ""), [reit.id for reit in REITS]))
    watch = "none" if params.get("watch") == "none" else ",".join(ids_from_param(params.get("watch", ""), ["embassy", "nexus"]))
    state = {
        "q": params.get("q", ""),
        "sector": params.get("sector", "all"),
        "min_yield": params.get("min_yield", "all"),
        "min_occupancy": params.get("min_occupancy", "all"),
        "max_leverage": params.get("max_leverage", "all"),
        "sort": params.get("sort", "market_cap"),
        "selected": params.get("selected", REITS[0].id),
        "asset_region": params.get("asset_region", "all"),
        "compare": compare,
        "watch": watch,
    }
    for reit in REITS:
        state[f"units_{reit.id}"] = params.get(f"units_{reit.id}", "0")
    return state


def default_state_values() -> dict[str, str]:
    return {
        "sort": "market_cap",
        "selected": REITS[0].id,
        "asset_region": "all",
        "compare": ",".join(reit.id for reit in REITS),
        "watch": "embassy,nexus",
    }


def should_keep_state_value(key: str, value: str | None) -> bool:
    if value in ("", None, "all", "0"):
        return False
    if default_state_values().get(key) == value:
        return False
    if key.startswith("units_") and value in ("0", "0.0"):
        return False
    return True


def state_query(state: dict[str, str], **updates: str) -> str:
    merged = dict(state)
    merged.update(updates)
    clean = {}
    for key, value in merged.items():
        if should_keep_state_value(key, value):
            clean[key] = value
    return urlencode(clean)


def page_url(page: str, state: dict[str, str], **updates: str) -> str:
    target = PAGE_ALIASES.get(page, page)
    if target not in PAGE_LABELS:
        target = "overview"
    query = state_query(state, **updates)
    return f"/{target}" + (f"?{query}" if query else "")


def hidden_state_inputs(state: dict[str, str], keys: list[str]) -> str:
    inputs = []
    for key in keys:
        value = state.get(key)
        if should_keep_state_value(key, value):
            inputs.append(f'<input type="hidden" name="{escape(key)}" value="{escape(str(value))}">')
    return "".join(inputs)


def search_text(reit: Reit) -> str:
    parts = [reit.name, reit.ticker, reit.sponsor, reit.sector]
    parts += [item for tenant in reit.tenants for item in (tenant[0], str(tenant[1]))]
    parts += [item for asset in reit.assets for item in asset]
    return " ".join(parts).lower()


def filtered_reits(state: dict[str, str]) -> list[Reit]:
    query = state["q"].strip().lower()
    min_yield = None if state["min_yield"] == "all" else float(state["min_yield"])
    min_occupancy = None if state["min_occupancy"] == "all" else float(state["min_occupancy"])
    max_leverage = None if state["max_leverage"] == "all" else float(state["max_leverage"])
    rows = []
    for reit in REITS:
        if query and query not in search_text(reit):
            continue
        if state["sector"] != "all" and reit.sector != state["sector"]:
            continue
        if min_yield is not None and reit.distribution_yield < min_yield:
            continue
        if min_occupancy is not None and reit.occupancy < min_occupancy:
            continue
        if max_leverage is not None and reit.leverage > max_leverage:
            continue
        rows.append(reit)
    sort_key = state["sort"]
    sorters = {
        "market_cap": lambda reit: reit.market_cap,
        "yield": lambda reit: reit.distribution_yield,
        "occupancy": lambda reit: reit.occupancy,
        "leverage": lambda reit: -reit.leverage,
        "price_to_nav": lambda reit: -(reit.price / reit.nav),
    }
    rows.sort(key=sorters.get(sort_key, sorters["market_cap"]), reverse=True)
    return rows


def render_options(current: str, options: list[str]) -> str:
    html = ['<option value="all">All sectors</option>']
    for option in options:
        selected = " selected" if option == current else ""
        html.append(f'<option value="{escape(option)}"{selected}>{escape(option)}</option>')
    return "".join(html)


def selected_reit(state: dict[str, str]) -> Reit:
    return next((reit for reit in REITS if reit.id == state["selected"]), REITS[0])


REGIONS = {
    "mumbai": ("Mumbai region", "mumbai"),
    "bengaluru": ("Bengaluru", "bengaluru"),
    "delhi": ("Delhi NCR", "delhi"),
    "hyderabad": ("Hyderabad", "hyderabad"),
    "pune": ("Pune", "pune"),
}


def asset_region(city: str) -> str | None:
    city_lower = city.lower()
    if "bengaluru" in city_lower:
        return "bengaluru"
    if "mumbai" in city_lower:
        return "mumbai"
    if "pune" in city_lower:
        return "pune"
    if "hyderabad" in city_lower:
        return "hyderabad"
    if any(token in city_lower for token in ("delhi", "ncr", "gurugram", "noida")):
        return "delhi"
    return None


def area_value(size: str) -> float:
    try:
        return float(size.split()[0])
    except (ValueError, IndexError):
        return 0.0


def region_asset_summary(all_assets: list[tuple[str, str, str, str, str]], region: str) -> dict[str, object]:
    assets = [
        (ticker, name, city, size, kind)
        for ticker, name, city, size, kind in all_assets
        if region == "all" or asset_region(city) == region
    ]
    total_area = sum(area_value(size) for _, _, _, size, _ in assets)
    top_assets = sorted(assets, key=lambda asset: area_value(asset[3]), reverse=True)[:3]
    label = "All tracked regions" if region == "all" else REGIONS.get(region, ("Other", ""))[0]
    return {
        "label": label,
        "asset_count": len(assets),
        "area": total_area,
        "reits": sorted({ticker for ticker, *_ in assets}),
        "top_assets": top_assets,
    }


def render_asset_summary(summary: dict[str, object]) -> str:
    reits = ", ".join(summary["reits"]) if summary["reits"] else "No tracked REITs"  # type: ignore[index]
    top_assets = summary["top_assets"]  # type: ignore[assignment]
    top_rows = "".join(
        f'<li><strong>{escape(name)}</strong><span>{ticker} · {escape(city)} · {size}</span></li>'
        for ticker, name, city, size, _ in top_assets
    ) or "<li><strong>No assets</strong><span>Select another region</span></li>"
    return f"""
      <aside class="asset-summary" id="assetSummary">
        <p class="eyebrow">Selected region</p>
        <h4>{escape(str(summary["label"]))}</h4>
        <div class="summary-metrics">
          <div><span>Assets</span><strong>{summary["asset_count"]}</strong></div>
          <div><span>Leasable area</span><strong>{summary["area"]:.1f} msf</strong></div>
        </div>
        <p class="summary-note">{escape(reits)}</p>
        <ul>{top_rows}</ul>
      </aside>
    """


def render_region_exposure(all_assets: list[tuple[str, str, str, str, str]], active_region: str) -> str:
    summaries = {region: region_asset_summary(all_assets, region) for region in REGIONS}
    max_area = max((float(summary["area"]) for summary in summaries.values()), default=1) or 1
    cards = []
    for region, summary in summaries.items():
        width = max(5, float(summary["area"]) / max_area * 100)
        reits = ", ".join(summary["reits"]) or "No REITs"  # type: ignore[index]
        cards.append(
            f"""
            <button class="region-card asset-filter {'active' if active_region == region else ''}" type="button" data-region="{region}">
              <span class="region-card-top"><strong>{escape(str(summary["label"]))}</strong><em>{summary["area"]:.1f} msf</em></span>
              <span class="region-meter"><i style="width:{width:.0f}%"></i></span>
              <span class="region-card-meta">{summary["asset_count"]} assets · {escape(reits)}</span>
            </button>
            """
        )
    return "".join(cards)


def render_map_pins(all_assets: list[tuple[str, str, str, str, str]], active_region: str, state: dict[str, str]) -> str:
    buckets = {region: [] for region in REGIONS}
    for ticker, name, city, size, kind in all_assets:
        region = asset_region(city)
        if region:
            buckets[region].append((ticker, name, city, size, kind))

    pins = []
    for region, (label, class_name) in REGIONS.items():
        assets = buckets[region]
        total_area = sum(area_value(asset[3]) for asset in assets)
        reits = sorted({asset[0] for asset in assets})
        asset_names = ", ".join(asset[1] for asset in assets[:3])
        if len(assets) > 3:
            asset_names += f", +{len(assets) - 3} more"
        pin_size = clamp(20 + total_area * 0.75, 24, 46)
        tooltip = f"""
          <span class="pin-tooltip">
            <strong>{escape(label)}</strong>
            <span>{len(assets)} asset(s) · {total_area:.1f} msf</span>
            <span>{escape(", ".join(reits) or "No tracked REITs")}</span>
            <small>{escape(asset_names or "No tracked assets")}</small>
          </span>
        """
        aria = f"{label}: {len(assets)} assets, {total_area:.1f} msf, REITs {', '.join(reits) or 'none'}"
        pins.append(
            f"""
            <button class="pin {class_name} {"active" if active_region == region else ""}" style="--pin-size:{pin_size:.0f}px" type="button" data-region="{region}" aria-label="{escape(aria)}">
              <span class="pin-count">{len(assets)}</span>
              <span class="pin-label"><strong>{escape(label)}</strong><small>{total_area:.1f} msf</small></span>
              {tooltip}
            </button>
            """
        )
    return "".join(pins)


def render_select_options(current: str, options: list[tuple[str, str]]) -> str:
    return "".join(f'<option value="{escape(value)}"{" selected" if value == current else ""}>{escape(label)}</option>' for value, label in options)


def number_input_value(value: str) -> str:
    try:
        number = float(value)
        return "" if number == 0 else str(int(number) if number.is_integer() else number)
    except ValueError:
        return ""


def quote_freshness(live_count: int) -> str:
    fetched_at = float(QUOTE_CACHE.get("fetched_at") or 0)
    checked = time.strftime("%d %b %Y, %I:%M %p", time.localtime(fetched_at)) if fetched_at else "not checked yet"
    market_text = (
        f"Market prices checked {checked}; live feed connected for {live_count}/{len(REITS)} REITs."
        if live_count
        else f"Market feed checked {checked}; saved prices are shown where live prices are unavailable."
    )
    return f"""
      <div class="data-freshness">
        <span>{escape(market_text)}</span>
        <span>Financial, portfolio, tenant, risk, and ESG data: prototype filing dataset reviewed Jun 2026.</span>
      </div>
    """


def render_page(path: str) -> str:
    page = current_page(path)
    state = request_state(path)
    quotes, quote_error = fetch_live_quotes()
    live_count = sum(1 for reit in REITS if reit.quote_symbol in quotes)
    selected = selected_reit(state)
    rows = filtered_reits(state)
    compared_reits = [reit for reit in REITS if reit.id in ids_from_param(state["compare"], [reit.id for reit in REITS])]
    watched_ids = set(ids_from_param(state["watch"], []))
    sectors = sorted({reit.sector for reit in REITS})
    total_market_cap = sum(live_market_cap_cr(reit, quotes) for reit in REITS)
    avg_yield = sum(reit.distribution_yield for reit in REITS) / len(REITS)
    avg_occupancy = sum(reit.occupancy for reit in REITS) / len(REITS)
    total_area = sum(reit.area for reit in REITS)
    all_assets = [(reit.ticker, *asset) for reit in REITS for asset in reit.assets]
    all_filings = [(reit.ticker, *filing) for reit in REITS for filing in reit.filings]
    asset_records = [
        {
            "ticker": ticker,
            "name": name,
            "city": city,
            "size": size,
            "kind": kind,
            "region": asset_region(city) or "other",
        }
        for ticker, name, city, size, kind in all_assets
    ]
    asset_records_json = json.dumps(asset_records).replace("<", "\\u003c")
    selected_price = live_value(selected, quotes, "price", selected.price)
    selected_market_cap = live_market_cap_cr(selected, quotes)
    data_status = (
        f"Live market feed connected for {live_count}/{len(REITS)} REITs"
        if live_count
        else "Live market feed unavailable; showing last saved market values"
    )
    data_detail = "Market data: live quote feed. Financial, tenant, risk, ESG, and property data: filing-sourced dataset pending official extraction."

    filter_hidden = "".join(
        f'<input type="hidden" name="units_{reit.id}" value="{escape(state[f"units_{reit.id}"])}">'
        for reit in REITS
    )
    table_rows = "".join(
        f"""
        <tr class="{'selected' if reit.id == selected.id else ''}">
          <td><a class="name" href="{page_url('screener', state, selected=reit.id)}"><strong>{escape(reit.name)}</strong><span>{reit.ticker} · {escape(reit.sponsor)}</span></a></td>
          <td><span class="tag">{reit.sector}</span></td><td>{money(live_value(reit, quotes, "price", reit.price))}</td><td>{reit.distribution_yield:.1f}%</td><td>{money(reit.nav)}</td><td>{reit.occupancy}%</td><td>{reit.leverage}%</td><td>{live_value(reit, quotes, "price", reit.price) / reit.nav:.2f}x</td>
        </tr>
        """
        for reit in rows
    ) or '<tr><td colspan="7">No REITs match the current filters.</td></tr>'

    max_distribution = max(selected.distributions)
    bars = "".join(
        f'<div class="bar"><span style="height:{max(18, value / max_distribution * 100):.0f}%"></span>FY{22 + index}</div>'
        for index, value in enumerate(selected.distributions)
    )
    tenants = "".join(f'<div class="tenant"><strong>{escape(name)}</strong><span>{share}% of rentals</span></div>' for name, share in selected.tenants)
    scorecards = render_scorecards(quotes, selected)
    signal_charts = render_signal_charts(quotes)
    comparison_matrix = render_comparison_matrix(quotes, compared_reits)
    compare_score_summary = render_compare_score_summary(quotes, compared_reits)
    compare_preserved_inputs = hidden_state_inputs(state, ["q", "sector", "min_yield", "min_occupancy", "max_leverage", "sort", "selected", "watch", "asset_region"])
    data_freshness = quote_freshness(live_count)
    compare_checks = "".join(
        f'<label class="check"><input type="checkbox" name="compare_id" value="{reit.id}" {"checked" if reit in compared_reits else ""}> <span>{reit.ticker}</span></label>'
        for reit in REITS
    )
    watchlist = "".join(
        f"<a class=\"chip\" href=\"{page_url('screener', state, selected=reit.id)}\"><strong>{reit.ticker}</strong><span>{reit.distribution_yield:.1f}% yield · {reit.occupancy}% occ.</span></a>"
        for reit in REITS
        if reit.id in watched_ids
    ) or '<div class="chip"><strong>No watchlist</strong><span>Add a REIT from profile.</span></div>'
    updated_watch_ids = sorted((watched_ids ^ {selected.id}))
    updated_watch = ",".join(updated_watch_ids) if updated_watch_ids else "none"
    watch_action = "Remove from watchlist" if selected.id in watched_ids else "Add to watchlist"

    portfolio_rows = []
    total_value = 0.0
    total_income = 0.0
    for reit in REITS:
        try:
            units = float(state[f"units_{reit.id}"] or 0)
        except ValueError:
            units = 0
        price = float(live_value(reit, quotes, "price", reit.price))
        value = units * price
        income = units * reit.distribution
        total_value += value
        total_income += income
        portfolio_rows.append(
            f'<tr data-price="{price:.4f}" data-dpu="{reit.distribution:.4f}"><td>{reit.ticker}</td><td><input name="units_{reit.id}" value="{escape(number_input_value(state[f"units_{reit.id}"]))}" inputmode="decimal" placeholder="0"></td><td class="row-value">{money(value)}</td><td class="row-income">{money(income)}</td></tr>'
        )
    portfolio_yield = (total_income / total_value * 100) if total_value else 0
    result_note = f'{len(rows)} result(s)'
    if state["q"].strip():
        result_note += f' matching "{escape(state["q"].strip())}" across REIT, ticker, sponsor, tenant, city, and asset fields'
    active_asset_region = state["asset_region"] if state["asset_region"] in REGIONS else "all"
    visible_assets = [
        (ticker, name, city, size, kind)
        for ticker, name, city, size, kind in all_assets
        if active_asset_region == "all" or asset_region(city) == active_asset_region
    ]
    asset_filter_label = "all tracked assets" if active_asset_region == "all" else f"{REGIONS[active_asset_region][0]} assets"
    assets = "".join(
        f'<article class="asset" data-region="{asset_region(city) or "other"}"><strong>{escape(name)}</strong><div class="meta"><span>{ticker}</span><span>{escape(city)}</span><span>{size}</span><span>{escape(kind)}</span></div></article>'
        for ticker, name, city, size, kind in visible_assets
    )
    map_pins = render_map_pins(all_assets, active_asset_region, state)
    region_exposure = render_region_exposure(all_assets, active_asset_region)
    selected_asset_summary = render_asset_summary(region_asset_summary(all_assets, active_asset_region))
    filings = "".join(
        f'<article class="filing"><strong>{escape(title)}</strong><div class="meta"><span class="tag">{ticker}</span><span>{escape(kind)}</span><span>{escape(date)}</span></div></article>'
        for ticker, title, kind, date in all_filings
    )

    nav_links = "".join(
        f'<a class="{"active" if key == page else ""}" href="{page_url(key, state)}">{label}</a>'
        for key, label in PAGES
    )
    overview_section = f"""
      <section id="overview" class="hero">
        <div><p class="eyebrow">India listed REITs</p><h2>All core REIT metrics in one Python workspace.</h2><p class="note">{escape(data_status)}. {escape(data_detail)}</p></div>
        <form class="actions" method="get" action="/screener">
          <input type="hidden" name="compare" value="{escape(state['compare'])}"><input type="hidden" name="watch" value="{escape(state['watch'])}"><input type="hidden" name="selected" value="{escape(selected.id)}">{filter_hidden}
          <label class="field">Search REIT data<input name="q" value="{escape(state['q'])}" placeholder="Try NXST, Brookfield, Bengaluru, IBM"></label>
          <button class="btn" type="submit">Search</button><a class="btn" href="{page_url('overview', state, q='')}">Clear search</a>
        </form>
      </section>
      <section class="metrics">
        <article class="metric"><span>Total market cap</span><strong>{crore(total_market_cap)}</strong><small>Across tracked listed REITs</small></article>
        <article class="metric"><span>Average yield</span><strong>{avg_yield:.1f}%</strong><small>Trailing distribution yield</small></article>
        <article class="metric"><span>Average occupancy</span><strong>{avg_occupancy:.0f}%</strong><small>Committed portfolio occupancy</small></article>
        <article class="metric"><span>Net leasable area</span><strong>{total_area:.1f} msf</strong><small>Million square feet</small></article>
      </section>
    """
    screener_section = f"""
      <section class="grid">
        <section id="screener" class="panel">
          <div class="head"><div><p class="eyebrow">Screener</p><h3>REIT universe</h3><p class="note">Search checks REIT name, ticker, sponsor, tenant names, city, and asset names.</p></div><form class="filters" method="get" action="/screener"><input type="hidden" name="compare" value="{escape(state['compare'])}"><input type="hidden" name="watch" value="{escape(state['watch'])}"><input type="hidden" name="selected" value="{escape(selected.id)}">{filter_hidden}<label class="field">Search<input name="q" value="{escape(state['q'])}" placeholder="Ticker, city, tenant, asset"></label><label class="field">Sector<select name="sector">{render_options(state['sector'], sectors)}</select></label><label class="field">Yield<select name="min_yield">{render_select_options(state['min_yield'], [('all','Any yield'),('7','Yield 7%+'),('6','Yield 6%+'),('5','Yield 5%+')])}</select></label><label class="field">Occupancy<select name="min_occupancy">{render_select_options(state['min_occupancy'], [('all','Any occupancy'),('90','90%+'),('85','85%+'),('80','80%+')])}</select></label><label class="field">Leverage<select name="max_leverage">{render_select_options(state['max_leverage'], [('all','Any leverage'),('20','Max 20%'),('30','Max 30%'),('35','Max 35%')])}</select></label><label class="field">Sort<select name="sort">{render_select_options(state['sort'], [('market_cap','Market cap'),('yield','Yield'),('occupancy','Occupancy'),('leverage','Lowest leverage'),('price_to_nav','Lowest P/NAV')])}</select></label><button class="btn">Filter</button><a class="btn" href="{page_url('screener', state, q='')}">Clear search</a></form></div>
          <div class="download-row"><a class="btn" href="/export/reits.csv">Download REIT data</a><span class="note">{result_note}</span></div>
          <div class="table"><table><thead><tr><th>REIT</th><th>Sector</th><th>Price</th><th>Yield</th><th>NAV/unit</th><th>Occ.</th><th>Debt</th><th>P/NAV</th></tr></thead><tbody>{table_rows}</tbody></table></div>
        </section>
        <section class="panel">
          <div class="head"><div><p class="eyebrow">Profile</p><h3>{escape(selected.name)}</h3></div><span class="pill">{selected.ticker}</span></div>
          <p class="summary">{escape(selected.summary)}</p>
          <div class="stats"><div class="stat"><span>Market cap</span><strong>{crore(selected_market_cap)}</strong></div><div class="stat"><span>Distribution</span><strong>{money(selected.distribution)} / unit</strong></div><div class="stat"><span>Price / NAV</span><strong>{selected_price / selected.nav:.2f}x</strong></div><div class="stat"><span>Leverage</span><strong>{selected.leverage}%</strong></div></div>
          <div class="download-row"><a class="btn" href="{page_url('screener', state, watch=updated_watch)}">{watch_action}</a></div>
          <div class="chart"><div class="title">Distribution history</div><div class="bars">{bars}</div></div>
          <div class="tenants"><div class="title">Top tenants</div>{tenants}</div>
        </section>
      </section>
    """
    signals_section = f"""
      <section id="signals" class="panel"><div class="head"><div><p class="eyebrow">Signals</p><h3>REIT scorecards and market charts</h3><p class="note">Scores combine dividend quality, valuation, debt, occupancy, and lease expiry risk into a quick decision layer.</p></div></div><div class="score-grid">{scorecards}</div><div class="signal-grid">{signal_charts}</div></section>
    """
    portfolio_export_query = urlencode({k: v for k, v in state.items() if k.startswith("units_") and v not in ("", "0")})
    portfolio_export_url = "/export/portfolio.csv" + (f"?{portfolio_export_query}" if portfolio_export_query else "")
    portfolio_section = f"""
      <section id="portfolio" class="panel"><div class="head"><div><p class="eyebrow">Portfolio lab</p><h3>Income and exposure calculator</h3><p class="note">Enter units held to estimate current value and annual distribution income using the live price feed and platform DPU data. Values update automatically.</p></div><div class="stats compact"><div class="stat"><span>Portfolio value</span><strong id="portfolioValue">{money(total_value)}</strong></div><div class="stat"><span>Annual income</span><strong id="portfolioIncome">{money(total_income)}</strong></div><div class="stat"><span>Income yield</span><strong id="portfolioYield">{portfolio_yield:.1f}%</strong></div></div></div><form id="portfolioForm" method="get" action="/portfolio"><input type="hidden" name="q" value="{escape(state['q'])}"><input type="hidden" name="sector" value="{escape(state['sector'])}"><input type="hidden" name="min_yield" value="{escape(state['min_yield'])}"><input type="hidden" name="min_occupancy" value="{escape(state['min_occupancy'])}"><input type="hidden" name="max_leverage" value="{escape(state['max_leverage'])}"><input type="hidden" name="sort" value="{escape(state['sort'])}"><input type="hidden" name="selected" value="{escape(selected.id)}"><input type="hidden" name="compare" value="{escape(state['compare'])}"><input type="hidden" name="watch" value="{escape(state['watch'])}"><input type="hidden" name="asset_region" value="{escape(state['asset_region'])}"><div class="table"><table><thead><tr><th>REIT</th><th>Units</th><th>Current value</th><th>Annual distribution</th></tr></thead><tbody>{"".join(portfolio_rows)}</tbody></table></div><div class="download-row"><a class="btn" href="{portfolio_export_url}">Download portfolio</a></div></form></section>
    """
    compare_section = f"""
      <section id="compare" class="panel"><div class="head"><div><p class="eyebrow">Compare all parameters</p><h3>One platform comparison matrix</h3><p class="note">Choose REITs, then move between grouped metric tabs. Scores summarize income, risk, valuation, and portfolio quality.</p></div><form id="compareForm" class="compare-picker" method="get" action="/compare">{compare_preserved_inputs}<div class="checkgrid">{compare_checks}</div><button class="btn">Update comparison</button></form></div>{data_freshness}{compare_score_summary}<div class="download-row"><a class="btn" href="/export/comparison.csv?compare={escape(state['compare'])}">Download comparison</a></div>{comparison_matrix}</section>
    """
    assets_section = f"""
      <section id="assets" class="panel"><div class="head"><div><p class="eyebrow">Assets</p><h3>Portfolio map view</h3><p class="note">Marker numbers show asset count. Marker size and the bars below show leasable area in msf.</p></div><span id="assetCountPill" class="pill">{len(visible_assets)} / {len(all_assets)} assets</span></div><div class="asset-filter-row"><button class="btn asset-filter {'active' if active_asset_region == 'all' else ''}" type="button" data-region="all">All regions</button><span id="assetFilterStatus" class="note">Showing {escape(asset_filter_label)}</span></div><div class="assetgrid asset-layout"><div class="asset-viz"><div class="map"><div class="maplabel">Geographic concentration</div><div class="map-legend"><span><i></i>Marker size = area</span><span>Number = assets</span></div>{map_pins}</div><div class="region-exposure"><div class="title">Regional exposure by leasable area</div>{region_exposure}</div></div><div class="asset-side">{selected_asset_summary}<div class="list asset-list">{assets}</div></div></div><script type="application/json" id="assetData">{asset_records_json}</script></section>
    """
    filings_section = f"""
      <section id="filings" class="panel"><div class="head"><div><p class="eyebrow">Filings hub</p><h3>Latest updates</h3></div></div><div class="list">{filings}</div></section>
    """
    page_content = {
        "overview": overview_section,
        "screener": screener_section,
        "signals": signals_section,
        "portfolio": portfolio_section,
        "compare": compare_section,
        "assets": assets_section,
        "filings": filings_section,
    }[page]

    return f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>REIT Radar | {PAGE_LABELS[page]}</title><link rel="stylesheet" href="/static/styles.css?v=4"></head>
<body>
  <div class="shell">
    <aside class="sidebar">
      <div class="brand"><div class="mark">R</div><div><h1>REIT Radar</h1></div></div>
      <nav class="nav">{nav_links}</nav>
      <section class="watch"><div class="kicker">Watchlist</div>{watchlist}</section>
    </aside>
    <main class="main page-{page}">
      {page_content}
    </main>
  </div>
  <script defer src="/static/app.js?v=8"></script>
</body>
</html>"""


def comparison_rows(quotes: dict[str, dict[str, float | int]], compared_reits: list[Reit]) -> list[dict[str, object]]:
    rows = []
    for group, metrics in comparison_sections(quotes):
        for label, getter, formatter, _ in metrics:
            row: dict[str, object] = {"group": group, "parameter": label}
            for reit in compared_reits:
                row[reit.ticker] = formatter(getter(reit))
            rows.append(row)
    return rows


def portfolio_rows_from_path(path: str, quotes: dict[str, dict[str, float | int]]) -> list[dict[str, object]]:
    state = request_state(path)
    rows = []
    for reit in REITS:
        try:
            units = float(state[f"units_{reit.id}"] or 0)
        except ValueError:
            units = 0
        price = float(live_value(reit, quotes, "price", reit.price))
        rows.append(
            {
                "ticker": reit.ticker,
                "name": reit.name,
                "units": units,
                "price": round(price, 2),
                "current_value": round(units * price, 2),
                "annual_distribution_income": round(units * reit.distribution, 2),
                "distribution_yield": reit.distribution_yield,
            }
        )
    return rows


class ReitHandler(BaseHTTPRequestHandler):
    def send_bytes(self, payload: bytes, content_type: str, filename: str | None = None) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(payload)

    def send_redirect(self, location: str) -> None:
        self.send_response(302)
        self.send_header("Location", location)
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path.startswith("/static/"):
            asset_name = parsed.path.removeprefix("/static/")
            asset_path = STATIC_DIR / asset_name
            if not asset_path.is_file() or asset_path.parent != STATIC_DIR:
                self.send_error(404, "Static asset not found")
                return
            content_type = mimetypes.guess_type(asset_path.name)[0] or "application/octet-stream"
            self.send_bytes(asset_path.read_bytes(), content_type)
            return
        quotes, quote_error = fetch_live_quotes()
        if parsed.path == "/api/reits":
            self.send_bytes(json_response([reit_payload(reit, quotes) for reit in REITS]), "application/json; charset=utf-8")
            return
        if parsed.path.startswith("/api/reits/"):
            reit_id = parsed.path.rsplit("/", 1)[-1]
            reit = next((item for item in REITS if item.id == reit_id), None)
            if not reit:
                self.send_error(404, "REIT not found")
                return
            self.send_bytes(json_response(reit_payload(reit, quotes)), "application/json; charset=utf-8")
            return
        if parsed.path == "/api/quotes":
            payload = {"source": "Yahoo Finance chart endpoint", "error": quote_error, "quotes": quotes}
            self.send_bytes(json_response(payload), "application/json; charset=utf-8")
            return
        if parsed.path == "/export/reits.csv":
            rows = [reit_payload(reit, quotes) for reit in REITS]
            fields = ["id", "name", "ticker", "quote_symbol", "sector", "price", "market_cap_cr", "distribution_yield", "nav_per_unit", "price_to_nav", "occupancy", "leverage", "area_msf", "wale", "gav_cr", "ndcf_cr"]
            self.send_bytes(csv_response(rows, fields), "text/csv; charset=utf-8", "reit_radar_universe.csv")
            return
        if parsed.path == "/export/comparison.csv":
            state = request_state(self.path)
            compared_reits = [reit for reit in REITS if reit.id in ids_from_param(state["compare"], [reit.id for reit in REITS])]
            rows = comparison_rows(quotes, compared_reits)
            fields = ["group", "parameter"] + [reit.ticker for reit in compared_reits]
            self.send_bytes(csv_response(rows, fields), "text/csv; charset=utf-8", "reit_radar_comparison.csv")
            return
        if parsed.path == "/export/portfolio.csv":
            rows = portfolio_rows_from_path(self.path, quotes)
            fields = ["ticker", "name", "units", "price", "current_value", "annual_distribution_income", "distribution_yield"]
            self.send_bytes(csv_response(rows, fields), "text/csv; charset=utf-8", "reit_radar_portfolio.csv")
            return
        canonical = page_url(current_page(self.path), request_state(self.path))
        current = parsed.path + (f"?{parsed.query}" if parsed.query else "")
        if current != canonical:
            self.send_redirect(canonical)
            return
        page = render_page(self.path).encode("utf-8")
        self.send_bytes(page, "text/html; charset=utf-8")

    def log_message(self, format: str, *args: object) -> None:
        return


def run(host: str = "127.0.0.1", port: int = 4000) -> None:
    server = ThreadingHTTPServer((host, port), ReitHandler)
    print(f"REIT Radar running at http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()
