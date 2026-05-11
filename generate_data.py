"""
Generate a realistic India traffic dataset for TrafficIQ.
65,000+ rows covering 5 cities, ~100 roads, 2 years of hourly data.
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import os

np.random.seed(42)

ROADS = {
    "Bangalore": [
        "100 Feet Road","Anil Kumble Circle","Ballari Road","CMH Road",
        "Hebbal Flyover","ITPL Main Road","Jayanagar 4th Block",
        "Marathahalli Bridge","Ring Road East","Ring Road South",
        "Sarjapur Road","Sony World Junction","South End Circle",
        "Trinity Circle","Tumkur Road","Yeshwanthpur Circle"
    ],
    "Mumbai": [
        "Andheri West Road","Bandra Flyover","Borivali National Park Road",
        "Colaba Causeway","Dadar Flyover","Eastern Express Highway",
        "Hill Road Bandra","Link Road Borivali","Mahim Causeway",
        "Malad Flyover","Palm Beach Road","Panvel Bypass",
        "SV Road","Thane Bridge","Western Express Highway","Worli Seaface"
    ],
    "Kolkata": [
        "AJC Bose Extension","AJC Bose Road","AQ Block Road","Alipore Road",
        "BBD Bag Circle","Behala Main Road","Chowringhee Road","EM Bypass",
        "Park Circus Intersection","Rabindra Sarani",
        "Salt Lake City Centre Road","Shyambazar More",
        "Ultadanga Bridge","Ultadanga More"
    ],
    "Chennai": [
        "Anna Salai","Anna Salai Junction","Chromepet Bypass","GST Road",
        "Kamakshi Hospital Road","Kilpauk Garden Road","Korattur High Road",
        "Koyambedu Market Road","LB Road","Medavakkam Road",
        "Mylapore High Road","Nandanam Junction","New Avadi Road",
        "OMR Extension","Perambur High Road","Pondy Bazaar Road",
        "Poonamalle High Road","Tambaram Bypass","Tidel Park Road",
        "Usman Road","Velachery Main Road","Virugambakkam Road"
    ],
    "Delhi": [
        "Chandni Chowk","Chhatarpur Road","DND Flyway",
        "Delhi Cantonment Road","Dwarka Expressway","GT Road",
        "Golf Course Road","Kalkanji Flyover","Mehrauli-Gurgaon Road",
        "NH-8 Junction","Noida Expressway","Outer Ring Road West",
        "Pitampura Road","Rajpath New Delhi","Rohini Flyover",
        "Southern Peripheral Road"
    ]
}

# City base congestion (higher = busier city)
CITY_BASE = {"Bangalore": 44, "Mumbai": 50, "Kolkata": 55, "Chennai": 38, "Delhi": 47}

# Road-specific offsets (some roads are inherently busier)
def road_offset(road):
    busy_keywords = ["Express", "Highway", "Flyover", "Bridge", "Causeway", "Junction", "Circle", "Intersection"]
    offset = sum(4 for kw in busy_keywords if kw.lower() in road.lower())
    return offset - 4  # center around 0

# Hourly pattern: peak at 8-9 AM and 6-7 PM
HOURLY_SHAPE = [
    -30,-35,-38,-36,-32,-20,-5,15,30,25,15,8,5,3,5,10,15,28,32,20,5,-10,-20,-28
]

# Festival dates 2023-2026 (India)
FESTIVAL_DATES = set()
festivals_raw = [
    # 2023
    "2023-01-14","2023-01-26","2023-03-08","2023-03-30","2023-04-04",
    "2023-04-07","2023-04-14","2023-04-22","2023-05-05","2023-06-04",
    "2023-08-15","2023-08-19","2023-08-30","2023-09-19","2023-09-28",
    "2023-10-02","2023-10-15","2023-10-24","2023-11-01","2023-11-12",
    "2023-11-13","2023-11-27","2023-12-25",
    # 2024
    "2024-01-14","2024-01-22","2024-01-26","2024-02-24","2024-03-25",
    "2024-03-29","2024-04-09","2024-04-14","2024-04-21","2024-05-23",
    "2024-06-17","2024-07-17","2024-08-15","2024-08-19","2024-08-26",
    "2024-09-07","2024-09-16","2024-10-02","2024-10-12","2024-10-31",
    "2024-11-01","2024-11-02","2024-11-15","2024-12-25",
    # 2025
    "2025-01-14","2025-01-26","2025-02-26","2025-03-14","2025-03-30",
    "2025-04-10","2025-04-14","2025-04-18","2025-05-12","2025-06-07",
    "2025-07-06","2025-08-09","2025-08-15","2025-08-16","2025-09-05",
    "2025-10-02","2025-10-02","2025-10-20","2025-10-21","2025-11-05",
    "2025-12-25",
    # 2026
    "2026-01-14","2026-01-26","2026-03-03","2026-03-20","2026-04-02",
    "2026-04-03","2026-04-14","2026-04-15","2026-05-01","2026-06-27",
    "2026-07-24","2026-08-15","2026-10-02","2026-11-10","2026-11-11",
    "2026-12-25"
]
for d in festivals_raw:
    FESTIVAL_DATES.add(d)

WEATHER_OPTIONS = ["Clear", "Overcast", "Rain", "Fog", "Windy"]
WEATHER_WEIGHTS = [0.45, 0.25, 0.15, 0.10, 0.05]

# Generate 2 years of daily samples (not every hour, just daily snapshots for efficiency)
start_date = datetime(2024, 1, 1)
end_date = datetime(2026, 4, 15)

rows = []
current = start_date
while current <= end_date:
    date_str = current.strftime("%Y-%m-%d")
    is_festival = int(date_str in FESTIVAL_DATES)
    weekday = current.weekday()  # 0=Mon, 6=Sun
    weekday_name = current.strftime("%A")
    is_weekend = int(weekday >= 5)
    month = current.month

    # Season effects
    season_factor = 0
    if month in [6, 7, 8, 9]:  # monsoon
        season_factor = 8
    elif month in [12, 1]:  # winter fog
        season_factor = 4

    for city, roads in ROADS.items():
        city_base = CITY_BASE[city]
        weather = np.random.choice(WEATHER_OPTIONS, p=WEATHER_WEIGHTS)

        # Weather effects on congestion
        w_effect = {"Clear": -5, "Overcast": 0, "Rain": 12, "Fog": 8, "Windy": 3}[weather]

        for road in roads:
            r_off = road_offset(road)

            # Weekday effect
            day_effects = {0: 8, 1: 5, 2: 3, 3: 5, 4: 10, 5: -12, 6: -18}
            d_eff = day_effects[weekday]

            # Festival effect
            fest_eff = 18 if is_festival else 0

            congestion = city_base + r_off + d_eff + w_effect + fest_eff + season_factor
            congestion += np.random.normal(0, 5)
            congestion = float(np.clip(congestion, 2, 98))

            speed = max(5.0, round(65 - congestion * 0.48 + np.random.normal(0, 3), 1))

            # Peak hour for this road/city
            peak_hour = 8 if weekday < 5 else 11
            if city in ["Kolkata"]: peak_hour = 10

            rows.append({
                "date": date_str,
                "city": city,
                "road": road,
                "weekday": weekday_name,
                "is_weekend": is_weekend,
                "is_festival": is_festival,
                "weather": weather,
                "month": month,
                "congestion": round(congestion, 1),
                "speed": speed,
                "peak_hour": peak_hour,
                "season_factor": season_factor
            })

    current += timedelta(days=1)

df = pd.DataFrame(rows)
os.makedirs("data", exist_ok=True)
df.to_csv("data/traffic_data.csv", index=False)
print(f"Generated {len(df):,} rows → data/traffic_data.csv")
print(df.head(3))
print(df.dtypes)
