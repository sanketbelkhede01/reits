from dataclasses import dataclass, field


@dataclass(frozen=True)
class Reit:
    id: str
    name: str
    ticker: str
    quote_symbol: str
    sponsor: str
    sector: str
    price: float
    market_cap: int
    distribution_yield: float
    nav: float
    occupancy: int
    leverage: int
    area: float
    distribution: float
    summary: str
    tenants: list[tuple[str, int]] = field(default_factory=list)
    distributions: list[float] = field(default_factory=list)
    assets: list[tuple[str, str, str, str]] = field(default_factory=list)
    filings: list[tuple[str, str, str]] = field(default_factory=list)
    exchange: str = "NSE / BSE"
    country: str = "India"
    listing_date: str = ""
    reit_type: str = ""
    previous_close: float = 0
    daily_change: float = 0
    week_52_high: float = 0
    week_52_low: float = 0
    volume_lakh: float = 0
    total_return_1y: float = 0
    dividend_frequency: str = "Quarterly"
    payout_ratio: int = 0
    next_distribution_date: str = ""
    revenue: int = 0
    noi: int = 0
    ebitda: int = 0
    ffo: int = 0
    affo: int = 0
    ndcf: int = 0
    net_income: int = 0
    cash_flow: int = 0
    debt_to_equity: float = 0
    interest_coverage: float = 0
    property_count: int = 0
    wale: float = 0
    gav: int = 0
    city_exposure: str = ""
    sector_exposure: str = ""
    top_property: str = ""
    tenant_concentration: int = 0
    lease_expiry_3y: int = 0
    tenant_industry_mix: str = ""
    rent_collection: int = 0
    price_to_ffo: float = 0
    enterprise_value: int = 0
    cap_rate: float = 0
    vacancy_risk: str = ""
    debt_maturity: str = ""
    interest_rate_sensitivity: str = ""
    geographic_risk: str = ""
    lease_expiry_risk: str = ""
    green_certification: str = ""
    esg_rating: str = ""
    energy_intensity: str = ""
    carbon_intensity: str = ""


REITS = [
    Reit(
        "embassy",
        "Embassy Office Parks REIT",
        "EMBASSY",
        "EMBASSY.NS",
        "Embassy Group / Blackstone",
        "Office",
        382,
        36200,
        6.8,
        401,
        87,
        28,
        45.4,
        21.2,
        "Large office-focused REIT with campuses across Bengaluru, Mumbai, Pune, and NCR, anchored by global technology and services tenants.",
        [("IBM", 12), ("Google", 8), ("JP Morgan", 7)],
        [18.6, 19.4, 20.1, 20.8, 21.2],
        [
            ("Embassy Manyata", "Bengaluru", "14.2 msf", "Office campus"),
            ("Embassy TechZone", "Pune", "5.5 msf", "Office park"),
            ("Express Towers", "Mumbai", "0.5 msf", "CBD office"),
        ],
        [("Q4 FY26 investor presentation", "Quarterly result", "May 2026"), ("Distribution announcement", "Income distribution", "Apr 2026")],
        listing_date="April 2019",
        reit_type="Commercial office",
        previous_close=379,
        daily_change=0.8,
        week_52_high=415,
        week_52_low=326,
        volume_lakh=8.4,
        total_return_1y=14.2,
        payout_ratio=92,
        next_distribution_date="July 2026",
        revenue=3960,
        noi=3150,
        ebitda=2890,
        ffo=2470,
        affo=2310,
        ndcf=2250,
        net_income=1500,
        cash_flow=2380,
        debt_to_equity=0.52,
        interest_coverage=4.6,
        property_count=14,
        wale=6.5,
        gav=58600,
        city_exposure="Bengaluru 73%, Mumbai 10%, Pune 9%, NCR 8%",
        sector_exposure="Office 96%, hospitality/solar 4%",
        top_property="Embassy Manyata",
        tenant_concentration=27,
        lease_expiry_3y=31,
        tenant_industry_mix="Technology, BFSI, consulting",
        rent_collection=99,
        price_to_ffo=15.4,
        enterprise_value=46200,
        cap_rate=7.8,
        vacancy_risk="Medium",
        debt_maturity="Well staggered",
        interest_rate_sensitivity="Medium",
        geographic_risk="High Bengaluru exposure",
        lease_expiry_risk="Medium",
        green_certification="LEED / IGBC assets",
        esg_rating="A-",
        energy_intensity="Moderate",
        carbon_intensity="Improving",
    ),
    Reit(
        "mindspace",
        "Mindspace Business Parks REIT",
        "MINDSPACE",
        "MINDSPACE.NS",
        "K Raheja Corp",
        "Office",
        354,
        21050,
        6.4,
        372,
        91,
        19,
        34.7,
        19.1,
        "Office REIT with a strong western India footprint and a mix of completed, under-construction, and future development assets.",
        [("Accenture", 10), ("Qualcomm", 7), ("Barclays", 5)],
        [16.9, 17.8, 18.4, 18.8, 19.1],
        [
            ("Mindspace Airoli", "Mumbai Region", "10.7 msf", "Office park"),
            ("Commerzone Yerwada", "Pune", "2.9 msf", "Office park"),
            ("Mindspace Madhapur", "Hyderabad", "12.8 msf", "Office park"),
        ],
        [("FY26 annual report", "Annual report", "Jun 2026"), ("Q4 FY26 earnings deck", "Quarterly result", "May 2026")],
        listing_date="August 2020",
        reit_type="Commercial office",
        previous_close=351,
        daily_change=0.9,
        week_52_high=389,
        week_52_low=303,
        volume_lakh=5.9,
        total_return_1y=12.7,
        payout_ratio=90,
        next_distribution_date="July 2026",
        revenue=2640,
        noi=2185,
        ebitda=1995,
        ffo=1660,
        affo=1585,
        ndcf=1520,
        net_income=980,
        cash_flow=1620,
        debt_to_equity=0.35,
        interest_coverage=5.8,
        property_count=11,
        wale=6.8,
        gav=33200,
        city_exposure="Mumbai Region 42%, Hyderabad 35%, Pune 16%, Chennai 7%",
        sector_exposure="Office 100%",
        top_property="Mindspace Airoli",
        tenant_concentration=22,
        lease_expiry_3y=28,
        tenant_industry_mix="Technology, telecom, BFSI",
        rent_collection=99,
        price_to_ffo=13.3,
        enterprise_value=27400,
        cap_rate=8.1,
        vacancy_risk="Low",
        debt_maturity="Comfortable",
        interest_rate_sensitivity="Low-medium",
        geographic_risk="Balanced office cities",
        lease_expiry_risk="Low-medium",
        green_certification="IGBC / LEED assets",
        esg_rating="A",
        energy_intensity="Low-moderate",
        carbon_intensity="Improving",
    ),
    Reit(
        "brookfield",
        "Brookfield India Real Estate Trust",
        "BIRET",
        "BIRET.NS",
        "Brookfield Asset Management",
        "Office",
        298,
        15140,
        7.2,
        335,
        84,
        34,
        29.1,
        20.5,
        "Office REIT backed by Brookfield, with institutional-grade business parks in gateway office markets and scope for acquisitions.",
        [("Cognizant", 11), ("TCS", 8), ("RBS", 5)],
        [18.7, 19.2, 19.4, 20.1, 20.5],
        [
            ("Candor TechSpace G2", "Gurugram", "3.9 msf", "Office campus"),
            ("Kensington", "Mumbai", "1.5 msf", "Office park"),
            ("Candor TechSpace N2", "Noida", "4.5 msf", "Office campus"),
        ],
        [("Q4 FY26 operating update", "Quarterly result", "May 2026"), ("Debt refinancing note", "Corporate update", "Mar 2026")],
        listing_date="February 2021",
        reit_type="Commercial office",
        previous_close=294,
        daily_change=1.4,
        week_52_high=337,
        week_52_low=252,
        volume_lakh=4.1,
        total_return_1y=10.4,
        payout_ratio=94,
        next_distribution_date="July 2026",
        revenue=2140,
        noi=1740,
        ebitda=1580,
        ffo=1325,
        affo=1240,
        ndcf=1195,
        net_income=710,
        cash_flow=1275,
        debt_to_equity=0.62,
        interest_coverage=3.9,
        property_count=9,
        wale=6.1,
        gav=26400,
        city_exposure="NCR 46%, Mumbai 24%, Kolkata 16%, Gurugram 14%",
        sector_exposure="Office 100%",
        top_property="Candor TechSpace G2",
        tenant_concentration=29,
        lease_expiry_3y=35,
        tenant_industry_mix="Technology, IT services, BFSI",
        rent_collection=98,
        price_to_ffo=11.2,
        enterprise_value=20300,
        cap_rate=8.5,
        vacancy_risk="Medium-high",
        debt_maturity="Moderate refinancing need",
        interest_rate_sensitivity="Medium-high",
        geographic_risk="NCR-led exposure",
        lease_expiry_risk="Medium",
        green_certification="LEED / GRIHA assets",
        esg_rating="BBB+",
        energy_intensity="Moderate",
        carbon_intensity="Moderate",
    ),
    Reit(
        "nexus",
        "Nexus Select Trust",
        "NXST",
        "NXST.NS",
        "Blackstone",
        "Retail",
        143,
        21700,
        5.5,
        151,
        96,
        16,
        10.5,
        8.1,
        "Retail-focused listed trust with premium consumption-led malls across Indian cities, supported by retail rents and hospitality exposure.",
        [("Lifestyle", 6), ("PVR INOX", 5), ("H&M", 4)],
        [6.7, 7.2, 7.5, 7.9, 8.1],
        [
            ("Select Citywalk", "Delhi NCR", "1.3 msf", "Retail mall"),
            ("Nexus Seawoods", "Mumbai Region", "1.0 msf", "Retail mall"),
            ("Nexus Koramangala", "Bengaluru", "0.6 msf", "Retail mall"),
        ],
        [("Q4 FY26 business update", "Quarterly result", "May 2026"), ("Distribution announcement", "Income distribution", "Apr 2026")],
        listing_date="May 2023",
        reit_type="Retail / consumption",
        previous_close=142,
        daily_change=0.7,
        week_52_high=161,
        week_52_low=126,
        volume_lakh=12.2,
        total_return_1y=18.9,
        payout_ratio=88,
        next_distribution_date="July 2026",
        revenue=2380,
        noi=1845,
        ebitda=1690,
        ffo=1390,
        affo=1320,
        ndcf=1260,
        net_income=890,
        cash_flow=1355,
        debt_to_equity=0.28,
        interest_coverage=6.4,
        property_count=17,
        wale=3.8,
        gav=29600,
        city_exposure="Delhi NCR 25%, Bengaluru 18%, Mumbai 15%, Hyderabad 12%, other 30%",
        sector_exposure="Retail 92%, hospitality/office 8%",
        top_property="Select Citywalk",
        tenant_concentration=15,
        lease_expiry_3y=48,
        tenant_industry_mix="Fashion, F&B, entertainment",
        rent_collection=99,
        price_to_ffo=16.1,
        enterprise_value=25100,
        cap_rate=7.1,
        vacancy_risk="Low",
        debt_maturity="Low near-term pressure",
        interest_rate_sensitivity="Low",
        geographic_risk="Diversified retail cities",
        lease_expiry_risk="Medium-high",
        green_certification="Select certified malls",
        esg_rating="A-",
        energy_intensity="Moderate-high",
        carbon_intensity="Improving",
    ),
]
