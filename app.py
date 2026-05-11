"""
TrafficIND — Predictive Congestion Forecasting System
Flask backend — updated with:
  1. Area-based route comparator (source/destination = place names, not road names)
  2. BFS routing through road graph for better route finding
  3. Weather API fixed for all cities (correct seasonal patterns)
  4. Time (hour/minute) parameter for future predictor and route comparator
  5. Date parameter for route comparator
  6. /api/areas endpoint for area dropdowns
"""
from flask import Flask, jsonify, request, render_template, session, redirect, url_for, g
import numpy as np, pickle, sqlite3, os, random
from datetime import datetime, date
from collections import deque
import pandas as pd

app = Flask(__name__)
app.secret_key = "trafficind_secret_2025_xK9mP"
ADMIN_USERNAME  = "admin"
ADMIN_PASSWORD  = "trafficind@2025"
DB_PATH         = os.path.join(os.path.dirname(__file__), "feedback.db")

FESTIVAL_DATES = {
    "2024-01-14","2024-01-22","2024-01-26","2024-02-24","2024-03-25","2024-03-29",
    "2024-04-09","2024-04-14","2024-04-21","2024-05-23","2024-06-17","2024-07-17",
    "2024-08-15","2024-08-19","2024-08-26","2024-09-07","2024-09-16","2024-10-02",
    "2024-10-12","2024-10-31","2024-11-01","2024-11-02","2024-11-15","2024-12-25",
    "2025-01-14","2025-01-26","2025-02-26","2025-03-14","2025-03-30","2025-04-10",
    "2025-04-14","2025-04-18","2025-05-12","2025-06-07","2025-07-06","2025-08-09",
    "2025-08-15","2025-08-16","2025-09-05","2025-10-02","2025-10-20","2025-10-21",
    "2025-11-05","2025-12-25",
    "2026-01-14","2026-01-26","2026-03-03","2026-03-20","2026-04-02","2026-04-03",
    "2026-04-14","2026-04-15","2026-05-01","2026-06-27","2026-07-24","2026-08-15",
    "2026-10-02","2026-11-10","2026-11-11","2026-12-25"
}

ROADS = {
    "Bangalore": [
        "100 Feet Road","Anil Kumble Circle","Ballari Road","CMH Road",
        "Hebbal Flyover","ITPL Main Road","Jayanagar 4th Block","Marathahalli Bridge",
        "Ring Road East","Ring Road South","Sarjapur Road","Sony World Junction",
        "South End Circle","Trinity Circle","Tumkur Road","Yeshwanthpur Circle"
    ],
    "Mumbai": [
        "Andheri West Road","Bandra Flyover","Borivali National Park Road","Colaba Causeway",
        "Dadar Flyover","Eastern Express Highway","Hill Road Bandra","Link Road Borivali",
        "Mahim Causeway","Malad Flyover","Palm Beach Road","Panvel Bypass",
        "SV Road","Thane Bridge","Western Express Highway","Worli Seaface"
    ],
    "Kolkata": [
        "AJC Bose Extension","AJC Bose Road","AQ Block Road","Alipore Road",
        "BBD Bag Circle","Behala Main Road","Chowringhee Road","EM Bypass",
        "Park Circus Intersection","Rabindra Sarani","Salt Lake City Centre Road",
        "Shyambazar More","Ultadanga Bridge","Ultadanga More"
    ],
    "Chennai": [
        "Anna Salai","Anna Salai Junction","Chromepet Bypass","GST Road",
        "Kamakshi Hospital Road","Kilpauk Garden Road","Korattur High Road",
        "Koyambedu Market Road","LB Road","Medavakkam Road","Mylapore High Road",
        "Nandanam Junction","New Avadi Road","OMR Extension","Perambur High Road",
        "Pondy Bazaar Road","Poonamalle High Road","Tambaram Bypass","Tidel Park Road",
        "Usman Road","Velachery Main Road","Virugambakkam Road"
    ],
    "Delhi": [
        "Chandni Chowk","Chhatarpur Road","DND Flyway","Delhi Cantonment Road",
        "Dwarka Expressway","GT Road","Golf Course Road","Kalkanji Flyover",
        "Mehrauli-Gurgaon Road","NH-8 Junction","Noida Expressway","Outer Ring Road West",
        "Pitampura Road","Rajpath New Delhi","Rohini Flyover","Southern Peripheral Road"
    ]
}
CITIES = ["Bangalore","Chennai","Delhi","Kolkata","Mumbai"]

# ── AREA / PLACE DEFINITIONS (for route comparator) ───────────────────────────
# Each area maps to the roads that serve it
CITY_AREAS = {
    "Bangalore": {
        "Hebbal":           ["Hebbal Flyover","Ballari Road"],
        "Yeshwanthpur":     ["Yeshwanthpur Circle","Tumkur Road"],
        "Indiranagar":      ["100 Feet Road","CMH Road"],
        "Whitefield":       ["ITPL Main Road","Marathahalli Bridge"],
        "Koramangala":      ["Sony World Junction","Ring Road East"],
        "Jayanagar":        ["Jayanagar 4th Block","South End Circle"],
        "Trinity/MG Road":  ["Trinity Circle","Anil Kumble Circle"],
        "Sarjapur":         ["Sarjapur Road","Ring Road South"],
    },
    "Mumbai": {
        "Borivali":         ["Borivali National Park Road","Link Road Borivali"],
        "Malad":            ["Malad Flyover","SV Road"],
        "Andheri":          ["Andheri West Road","Western Express Highway"],
        "Bandra":           ["Bandra Flyover","Hill Road Bandra"],
        "Dadar":            ["Dadar Flyover","Mahim Causeway"],
        "Thane":            ["Thane Bridge","Eastern Express Highway"],
        "Navi Mumbai":      ["Palm Beach Road","Panvel Bypass"],
        "Colaba":           ["Colaba Causeway","Worli Seaface"],
    },
    "Kolkata": {
        "Shyambazar":       ["Shyambazar More","Rabindra Sarani"],
        "Salt Lake":        ["Salt Lake City Centre Road","AQ Block Road"],
        "Ultadanga":        ["Ultadanga Bridge","Ultadanga More"],
        "Esplanade":        ["BBD Bag Circle","Chowringhee Road"],
        "Park Circus":      ["Park Circus Intersection","AJC Bose Road"],
        "Behala":           ["Behala Main Road","Alipore Road"],
        "EM Bypass Corridor":["EM Bypass","AJC Bose Extension"],
    },
    "Chennai": {
        "Poonamalle":       ["Poonamalle High Road","Koyambedu Market Road"],
        "Perambur":         ["Perambur High Road","New Avadi Road"],
        "T.Nagar":          ["Usman Road","Pondy Bazaar Road"],
        "Anna Salai":       ["Anna Salai","Anna Salai Junction"],
        "Mylapore":         ["Mylapore High Road","Nandanam Junction"],
        "Velachery":        ["Velachery Main Road","LB Road"],
        "OMR":              ["OMR Extension","Tidel Park Road"],
        "Tambaram":         ["Tambaram Bypass","GST Road"],
    },
    "Delhi": {
        "Rohini":           ["Rohini Flyover","Pitampura Road"],
        "Old Delhi":        ["Chandni Chowk","GT Road"],
        "Central Delhi":    ["Rajpath New Delhi","Outer Ring Road West"],
        "Noida Border":     ["Noida Expressway","DND Flyway"],
        "Dwarka":           ["Dwarka Expressway","Delhi Cantonment Road"],
        "South Delhi":      ["Kalkanji Flyover","Chhatarpur Road"],
        "Gurgaon":          ["Mehrauli-Gurgaon Road","NH-8 Junction"],
        "Golf Course":      ["Golf Course Road","Southern Peripheral Road"],
    }
}

# Road adjacency graph per city (bidirectional, for BFS routing)
ROAD_GRAPH = {
    "Bangalore": {
        "Hebbal Flyover":        ["Ballari Road","Yeshwanthpur Circle"],
        "Ballari Road":          ["Hebbal Flyover","Anil Kumble Circle"],
        "Yeshwanthpur Circle":   ["Hebbal Flyover","Tumkur Road","Ring Road South"],
        "Tumkur Road":           ["Yeshwanthpur Circle","Ring Road East"],
        "Anil Kumble Circle":    ["Ballari Road","Trinity Circle","100 Feet Road"],
        "Trinity Circle":        ["Anil Kumble Circle","CMH Road","Sony World Junction"],
        "CMH Road":              ["Trinity Circle","ITPL Main Road"],
        "ITPL Main Road":        ["CMH Road","Marathahalli Bridge"],
        "Marathahalli Bridge":   ["ITPL Main Road","Ring Road East"],
        "Ring Road East":        ["Marathahalli Bridge","Tumkur Road","Sarjapur Road"],
        "Sarjapur Road":         ["Ring Road East","Sony World Junction"],
        "Sony World Junction":   ["Sarjapur Road","Trinity Circle","100 Feet Road","Jayanagar 4th Block"],
        "100 Feet Road":         ["Anil Kumble Circle","Sony World Junction","Jayanagar 4th Block"],
        "Jayanagar 4th Block":   ["100 Feet Road","Sony World Junction","South End Circle"],
        "South End Circle":      ["Jayanagar 4th Block","Ring Road South"],
        "Ring Road South":       ["South End Circle","Yeshwanthpur Circle"],
    },
    "Mumbai": {
        "Borivali National Park Road": ["Link Road Borivali"],
        "Link Road Borivali":    ["Borivali National Park Road","Malad Flyover","SV Road"],
        "Malad Flyover":         ["Link Road Borivali","SV Road"],
        "SV Road":               ["Malad Flyover","Link Road Borivali","Andheri West Road","Western Express Highway"],
        "Western Express Highway":["SV Road","Thane Bridge","Bandra Flyover"],
        "Thane Bridge":          ["Western Express Highway","Eastern Express Highway"],
        "Eastern Express Highway":["Thane Bridge","Palm Beach Road","Dadar Flyover"],
        "Andheri West Road":     ["SV Road","Hill Road Bandra"],
        "Hill Road Bandra":      ["Andheri West Road","Bandra Flyover"],
        "Bandra Flyover":        ["Hill Road Bandra","Western Express Highway","Mahim Causeway","Dadar Flyover"],
        "Mahim Causeway":        ["Bandra Flyover","Dadar Flyover"],
        "Dadar Flyover":         ["Mahim Causeway","Bandra Flyover","Eastern Express Highway","Worli Seaface"],
        "Palm Beach Road":       ["Eastern Express Highway","Panvel Bypass"],
        "Panvel Bypass":         ["Palm Beach Road"],
        "Worli Seaface":         ["Dadar Flyover","Colaba Causeway"],
        "Colaba Causeway":       ["Worli Seaface"],
    },
    "Kolkata": {
        "Shyambazar More":           ["Rabindra Sarani","AJC Bose Extension"],
        "Rabindra Sarani":           ["Shyambazar More","BBD Bag Circle","Behala Main Road"],
        "AJC Bose Extension":        ["Shyambazar More","Ultadanga Bridge","AJC Bose Road"],
        "Ultadanga Bridge":          ["AJC Bose Extension","Ultadanga More"],
        "Ultadanga More":            ["Ultadanga Bridge","AQ Block Road"],
        "AQ Block Road":             ["Ultadanga More","Salt Lake City Centre Road"],
        "Salt Lake City Centre Road":["AQ Block Road","EM Bypass"],
        "AJC Bose Road":             ["AJC Bose Extension","BBD Bag Circle","Park Circus Intersection"],
        "BBD Bag Circle":            ["AJC Bose Road","Rabindra Sarani","Chowringhee Road"],
        "Chowringhee Road":          ["BBD Bag Circle","Park Circus Intersection","Alipore Road"],
        "Park Circus Intersection":  ["AJC Bose Road","Chowringhee Road","EM Bypass"],
        "EM Bypass":                 ["Park Circus Intersection","Salt Lake City Centre Road","Alipore Road"],
        "Behala Main Road":          ["Rabindra Sarani","Alipore Road"],
        "Alipore Road":              ["Behala Main Road","Chowringhee Road","EM Bypass"],
    },
    "Chennai": {
        "New Avadi Road":         ["Korattur High Road","Perambur High Road"],
        "Korattur High Road":     ["New Avadi Road","Koyambedu Market Road","Perambur High Road"],
        "Perambur High Road":     ["New Avadi Road","Korattur High Road"],
        "Poonamalle High Road":   ["Koyambedu Market Road","GST Road"],
        "Virugambakkam Road":     ["Koyambedu Market Road"],
        "Koyambedu Market Road":  ["Korattur High Road","Poonamalle High Road","Virugambakkam Road","Kilpauk Garden Road"],
        "Kilpauk Garden Road":    ["Koyambedu Market Road","Usman Road"],
        "Usman Road":             ["Kilpauk Garden Road","Anna Salai","Pondy Bazaar Road"],
        "Kamakshi Hospital Road": ["Anna Salai"],
        "Anna Salai":             ["Usman Road","Anna Salai Junction","Kamakshi Hospital Road","Pondy Bazaar Road"],
        "Pondy Bazaar Road":      ["Anna Salai","Usman Road","Mylapore High Road"],
        "Anna Salai Junction":    ["Anna Salai","Nandanam Junction"],
        "Nandanam Junction":      ["Anna Salai Junction","LB Road","Mylapore High Road"],
        "Mylapore High Road":     ["Pondy Bazaar Road","Nandanam Junction","LB Road"],
        "LB Road":                ["Nandanam Junction","Mylapore High Road","Velachery Main Road","Tidel Park Road"],
        "Velachery Main Road":    ["LB Road","Medavakkam Road"],
        "Medavakkam Road":        ["Velachery Main Road"],
        "Tidel Park Road":        ["LB Road","OMR Extension"],
        "OMR Extension":          ["Tidel Park Road"],
        "GST Road":               ["Poonamalle High Road","Chromepet Bypass"],
        "Chromepet Bypass":       ["GST Road","Tambaram Bypass"],
        "Tambaram Bypass":        ["Chromepet Bypass"],
    },
    "Delhi": {
        "Rohini Flyover":          ["Pitampura Road","Outer Ring Road West"],
        "Pitampura Road":          ["Rohini Flyover","GT Road"],
        "GT Road":                 ["Pitampura Road","Chandni Chowk","Delhi Cantonment Road"],
        "Chandni Chowk":           ["GT Road","Rajpath New Delhi"],
        "Rajpath New Delhi":       ["Chandni Chowk","DND Flyway","Outer Ring Road West"],
        "Outer Ring Road West":    ["Rohini Flyover","Rajpath New Delhi","Delhi Cantonment Road"],
        "Delhi Cantonment Road":   ["GT Road","Outer Ring Road West","Dwarka Expressway"],
        "Dwarka Expressway":       ["Delhi Cantonment Road","NH-8 Junction"],
        "NH-8 Junction":           ["Dwarka Expressway","Mehrauli-Gurgaon Road"],
        "Mehrauli-Gurgaon Road":   ["NH-8 Junction","Chhatarpur Road"],
        "Chhatarpur Road":         ["Mehrauli-Gurgaon Road","Kalkanji Flyover","Golf Course Road"],
        "DND Flyway":              ["Rajpath New Delhi","Noida Expressway","Kalkanji Flyover"],
        "Noida Expressway":        ["DND Flyway"],
        "Kalkanji Flyover":        ["DND Flyway","Chhatarpur Road","Southern Peripheral Road"],
        "Golf Course Road":        ["Chhatarpur Road","Southern Peripheral Road"],
        "Southern Peripheral Road":["Kalkanji Flyover","Golf Course Road"],
    }
}

# ── OFFLINE WEATHER ENGINE (correctly calibrated) ─────────────────────────────
CITY_CLIMATE = {
    "Bangalore": {
        1:("Clear",22),  2:("Clear",25),    3:("Clear",28),    4:("Overcast",30),
        5:("Overcast",29),6:("Rain",24),    7:("Rain",22),     8:("Rain",22),
        9:("Rain",23),  10:("Overcast",24), 11:("Clear",23),  12:("Clear",21)
    },
    "Mumbai": {
        1:("Clear",28),  2:("Clear",29),    3:("Clear",31),    4:("Clear",33),
        5:("Overcast",34),6:("Rain",30),    7:("Rain",28),     8:("Rain",28),
        9:("Rain",29),  10:("Overcast",31), 11:("Clear",31),  12:("Clear",29)
    },
    "Kolkata": {
        1:("Clear",19),  2:("Clear",22),    3:("Clear",28),    4:("Overcast",33),
        5:("Overcast",35),6:("Rain",32),    7:("Rain",30),     8:("Rain",30),
        9:("Rain",31),  10:("Clear",30),   11:("Clear",26),   12:("Clear",20)
    },
    # Chennai: Northeast monsoon (Oct-Dec), hot summers, mild SW monsoon
    "Chennai": {
        1:("Clear",27),  2:("Clear",29),    3:("Clear",32),    4:("Clear",34),
        5:("Overcast",37),6:("Overcast",38),7:("Overcast",37), 8:("Overcast",36),
        9:("Rain",34),  10:("Rain",30),    11:("Rain",27),    12:("Rain",25)
    },
    # Delhi: fog in winters, hot+windy summers, monsoon Jul-Sep
    "Delhi": {
        1:("Fog",14),    2:("Fog",17),      3:("Clear",24),    4:("Clear",33),
        5:("Windy",39), 6:("Windy",42),    7:("Rain",36),     8:("Rain",34),
        9:("Rain",33),  10:("Clear",30),   11:("Fog",21),     12:("Fog",14)
    },
}
WEATHER_CONG_DELTA  = {"Clear":-5,"Overcast":2,"Rain":12,"Fog":8,"Windy":4}
WEATHER_SPEED_DELTA = {"Clear":3,"Overcast":-1,"Rain":-7,"Fog":-5,"Windy":-2}

def get_weather(city, month=None):
    m = month or datetime.today().month
    cond, temp = CITY_CLIMATE.get(city, CITY_CLIMATE["Bangalore"]).get(m, ("Clear",28))
    return {"condition": cond, "temp_c": temp}

# ── CITY MAP DATA (with lat/lon for Leaflet) ───────────────────────────────────
CITY_MAP_DATA = {
    "Bangalore": {
        "width":500,"height":420,
        "lat":12.9716,"lon":77.5946,"zoom":12,
        "nodes":[
            {"road":"Hebbal Flyover","x":200,"y":60,"area":"Hebbal","lat":13.0358,"lon":77.5968},
            {"road":"Yeshwanthpur Circle","x":110,"y":110,"area":"Yeshwanthpur","lat":13.0229,"lon":77.5497},
            {"road":"Tumkur Road","x":80,"y":150,"area":"Yeshwanthpur","lat":13.0156,"lon":77.5211},
            {"road":"Ballari Road","x":220,"y":90,"area":"Hebbal","lat":13.0297,"lon":77.5963},
            {"road":"Anil Kumble Circle","x":230,"y":150,"area":"Trinity/MG Road","lat":12.9821,"lon":77.6094},
            {"road":"Trinity Circle","x":270,"y":175,"area":"Trinity/MG Road","lat":12.9719,"lon":77.6212},
            {"road":"CMH Road","x":320,"y":160,"area":"Indiranagar","lat":12.9784,"lon":77.6408},
            {"road":"ITPL Main Road","x":390,"y":120,"area":"Whitefield","lat":12.9855,"lon":77.7294},
            {"road":"Marathahalli Bridge","x":385,"y":200,"area":"Whitefield","lat":12.9561,"lon":77.7009},
            {"road":"Ring Road East","x":370,"y":260,"area":"Koramangala","lat":12.9352,"lon":77.6733},
            {"road":"Sarjapur Road","x":350,"y":320,"area":"Sarjapur","lat":12.9082,"lon":77.6839},
            {"road":"Sony World Junction","x":290,"y":265,"area":"Koramangala","lat":12.9347,"lon":77.6274},
            {"road":"100 Feet Road","x":260,"y":235,"area":"Indiranagar","lat":12.9698,"lon":77.6412},
            {"road":"Jayanagar 4th Block","x":220,"y":305,"area":"Jayanagar","lat":12.9299,"lon":77.5827},
            {"road":"South End Circle","x":188,"y":325,"area":"Jayanagar","lat":12.9241,"lon":77.5828},
            {"road":"Ring Road South","x":148,"y":282,"area":"Sarjapur","lat":12.9365,"lon":77.5598},
        ],
        "edges":[
            ["Hebbal Flyover","Ballari Road"],["Ballari Road","Anil Kumble Circle"],
            ["Anil Kumble Circle","Trinity Circle"],["Trinity Circle","CMH Road"],
            ["CMH Road","ITPL Main Road"],["ITPL Main Road","Marathahalli Bridge"],
            ["Marathahalli Bridge","Ring Road East"],["Ring Road East","Sarjapur Road"],
            ["Sarjapur Road","Sony World Junction"],["Sony World Junction","100 Feet Road"],
            ["100 Feet Road","Jayanagar 4th Block"],["Jayanagar 4th Block","South End Circle"],
            ["South End Circle","Ring Road South"],["Ring Road South","Yeshwanthpur Circle"],
            ["Yeshwanthpur Circle","Tumkur Road"],["Anil Kumble Circle","100 Feet Road"],
            ["Trinity Circle","Sony World Junction"],["Hebbal Flyover","Yeshwanthpur Circle"],
        ]
    },
    "Mumbai": {
        "width":480,"height":520,
        "lat":19.0760,"lon":72.8777,"zoom":12,
        "nodes":[
            {"road":"Borivali National Park Road","x":120,"y":50,"area":"Borivali","lat":19.2307,"lon":72.8560},
            {"road":"Link Road Borivali","x":155,"y":95,"area":"Borivali","lat":19.2177,"lon":72.8562},
            {"road":"Malad Flyover","x":165,"y":145,"area":"Malad","lat":19.1886,"lon":72.8482},
            {"road":"SV Road","x":210,"y":165,"area":"Malad","lat":19.1764,"lon":72.8427},
            {"road":"Andheri West Road","x":185,"y":210,"area":"Andheri","lat":19.1136,"lon":72.8697},
            {"road":"Western Express Highway","x":260,"y":125,"area":"Andheri","lat":19.1197,"lon":72.8681},
            {"road":"Thane Bridge","x":375,"y":145,"area":"Thane","lat":19.1973,"lon":72.9757},
            {"road":"Eastern Express Highway","x":330,"y":205,"area":"Thane","lat":19.1099,"lon":72.9118},
            {"road":"Hill Road Bandra","x":198,"y":272,"area":"Bandra","lat":19.0596,"lon":72.8295},
            {"road":"Bandra Flyover","x":228,"y":305,"area":"Bandra","lat":19.0544,"lon":72.8402},
            {"road":"Mahim Causeway","x":205,"y":345,"area":"Dadar","lat":19.0453,"lon":72.8429},
            {"road":"Dadar Flyover","x":248,"y":368,"area":"Dadar","lat":19.0177,"lon":72.8398},
            {"road":"Palm Beach Road","x":358,"y":285,"area":"Navi Mumbai","lat":19.0330,"lon":73.0169},
            {"road":"Panvel Bypass","x":415,"y":385,"area":"Navi Mumbai","lat":18.9894,"lon":73.1175},
            {"road":"Worli Seaface","x":228,"y":430,"area":"Colaba","lat":18.9940,"lon":72.8175},
            {"road":"Colaba Causeway","x":235,"y":490,"area":"Colaba","lat":18.9220,"lon":72.8347},
        ],
        "edges":[
            ["Borivali National Park Road","Link Road Borivali"],
            ["Link Road Borivali","Malad Flyover"],["Malad Flyover","SV Road"],
            ["SV Road","Andheri West Road"],["Andheri West Road","Hill Road Bandra"],
            ["Hill Road Bandra","Bandra Flyover"],["Bandra Flyover","Mahim Causeway"],
            ["Mahim Causeway","Dadar Flyover"],["Dadar Flyover","Worli Seaface"],
            ["Worli Seaface","Colaba Causeway"],["Western Express Highway","SV Road"],
            ["Western Express Highway","Thane Bridge"],
            ["Thane Bridge","Eastern Express Highway"],
            ["Eastern Express Highway","Palm Beach Road"],
            ["Palm Beach Road","Panvel Bypass"],["Bandra Flyover","Dadar Flyover"],
        ]
    },
    "Kolkata": {
        "width":460,"height":440,
        "lat":22.5726,"lon":88.3639,"zoom":12,
        "nodes":[
            {"road":"Shyambazar More","x":178,"y":68,"area":"Shyambazar","lat":22.5988,"lon":88.3782},
            {"road":"Ultadanga Bridge","x":278,"y":82,"area":"Ultadanga","lat":22.5911,"lon":88.3985},
            {"road":"Ultadanga More","x":288,"y":125,"area":"Ultadanga","lat":22.5828,"lon":88.3965},
            {"road":"AQ Block Road","x":338,"y":102,"area":"Salt Lake","lat":22.5831,"lon":88.4180},
            {"road":"Salt Lake City Centre Road","x":358,"y":152,"area":"Salt Lake","lat":22.5710,"lon":88.4268},
            {"road":"AJC Bose Extension","x":228,"y":142,"area":"EM Bypass Corridor","lat":22.5740,"lon":88.3875},
            {"road":"AJC Bose Road","x":208,"y":182,"area":"Park Circus","lat":22.5495,"lon":88.3703},
            {"road":"BBD Bag Circle","x":188,"y":222,"area":"Esplanade","lat":22.5697,"lon":88.3468},
            {"road":"Rabindra Sarani","x":158,"y":182,"area":"Shyambazar","lat":22.5783,"lon":88.3626},
            {"road":"Chowringhee Road","x":198,"y":262,"area":"Esplanade","lat":22.5535,"lon":88.3512},
            {"road":"Park Circus Intersection","x":258,"y":252,"area":"Park Circus","lat":22.5427,"lon":88.3705},
            {"road":"EM Bypass","x":328,"y":232,"area":"EM Bypass Corridor","lat":22.5329,"lon":88.3985},
            {"road":"Behala Main Road","x":128,"y":322,"area":"Behala","lat":22.4979,"lon":88.3177},
            {"road":"Alipore Road","x":158,"y":352,"area":"Behala","lat":22.5254,"lon":88.3286},
        ],
        "edges":[
            ["Shyambazar More","Rabindra Sarani"],["Shyambazar More","AJC Bose Extension"],
            ["AJC Bose Extension","AJC Bose Road"],["AJC Bose Road","BBD Bag Circle"],
            ["BBD Bag Circle","Rabindra Sarani"],["BBD Bag Circle","Chowringhee Road"],
            ["Chowringhee Road","Park Circus Intersection"],
            ["Park Circus Intersection","EM Bypass"],
            ["EM Bypass","Salt Lake City Centre Road"],
            ["Salt Lake City Centre Road","AQ Block Road"],
            ["Ultadanga Bridge","Ultadanga More"],["Ultadanga More","AQ Block Road"],
            ["Ultadanga Bridge","AJC Bose Extension"],
            ["Rabindra Sarani","Behala Main Road"],
            ["Behala Main Road","Alipore Road"],["Chowringhee Road","Alipore Road"],
        ]
    },
    "Chennai": {
        "width":480,"height":480,
        "lat":13.0827,"lon":80.2707,"zoom":12,
        "nodes":[
            {"road":"Poonamalle High Road","x":78,"y":122,"area":"Poonamalle","lat":13.0339,"lon":80.1686},
            {"road":"New Avadi Road","x":128,"y":82,"area":"Perambur","lat":13.1236,"lon":80.2143},
            {"road":"Korattur High Road","x":158,"y":122,"area":"Perambur","lat":13.1051,"lon":80.2041},
            {"road":"Virugambakkam Road","x":118,"y":195,"area":"Poonamalle","lat":13.0518,"lon":80.1985},
            {"road":"Koyambedu Market Road","x":138,"y":182,"area":"Poonamalle","lat":13.0724,"lon":80.1979},
            {"road":"Kilpauk Garden Road","x":188,"y":142,"area":"T.Nagar","lat":13.0825,"lon":80.2298},
            {"road":"Perambur High Road","x":228,"y":92,"area":"Perambur","lat":13.1185,"lon":80.2449},
            {"road":"Kamakshi Hospital Road","x":278,"y":202,"area":"Anna Salai","lat":13.0673,"lon":80.2417},
            {"road":"Usman Road","x":208,"y":182,"area":"T.Nagar","lat":13.0432,"lon":80.2317},
            {"road":"Anna Salai","x":238,"y":232,"area":"Anna Salai","lat":13.0481,"lon":80.2493},
            {"road":"Anna Salai Junction","x":258,"y":272,"area":"Mylapore","lat":13.0302,"lon":80.2521},
            {"road":"Nandanam Junction","x":268,"y":312,"area":"Mylapore","lat":13.0260,"lon":80.2483},
            {"road":"Pondy Bazaar Road","x":218,"y":262,"area":"T.Nagar","lat":13.0412,"lon":80.2388},
            {"road":"Mylapore High Road","x":298,"y":272,"area":"Mylapore","lat":13.0337,"lon":80.2673},
            {"road":"LB Road","x":308,"y":322,"area":"Velachery","lat":12.9984,"lon":80.2555},
            {"road":"Velachery Main Road","x":318,"y":382,"area":"Velachery","lat":12.9815,"lon":80.2209},
            {"road":"Medavakkam Road","x":368,"y":422,"area":"OMR","lat":12.9392,"lon":80.1996},
            {"road":"Tidel Park Road","x":368,"y":332,"area":"OMR","lat":12.9885,"lon":80.2489},
            {"road":"OMR Extension","x":398,"y":282,"area":"OMR","lat":12.9290,"lon":80.2304},
            {"road":"GST Road","x":218,"y":402,"area":"Tambaram","lat":12.9479,"lon":80.1318},
            {"road":"Chromepet Bypass","x":178,"y":432,"area":"Tambaram","lat":12.9513,"lon":80.1418},
            {"road":"Tambaram Bypass","x":138,"y":442,"area":"Tambaram","lat":12.9249,"lon":80.1267},
        ],
        "edges":[
            ["New Avadi Road","Korattur High Road"],["Korattur High Road","Koyambedu Market Road"],
            ["Koyambedu Market Road","Kilpauk Garden Road"],["Kilpauk Garden Road","Usman Road"],
            ["Usman Road","Anna Salai"],["Anna Salai","Anna Salai Junction"],
            ["Anna Salai Junction","Nandanam Junction"],["Nandanam Junction","LB Road"],
            ["LB Road","Velachery Main Road"],["Velachery Main Road","Medavakkam Road"],
            ["Tidel Park Road","OMR Extension"],["LB Road","Tidel Park Road"],
            ["Anna Salai","Pondy Bazaar Road"],["Pondy Bazaar Road","Mylapore High Road"],
            ["Mylapore High Road","LB Road"],["GST Road","Chromepet Bypass"],
            ["Chromepet Bypass","Tambaram Bypass"],
            ["Poonamalle High Road","Koyambedu Market Road"],
            ["Poonamalle High Road","GST Road"],["Perambur High Road","Korattur High Road"],
            ["Virugambakkam Road","Koyambedu Market Road"],
            ["Kamakshi Hospital Road","Anna Salai"],
        ]
    },
    "Delhi": {
        "width":500,"height":460,
        "lat":28.6139,"lon":77.2090,"zoom":11,
        "nodes":[
            {"road":"Rohini Flyover","x":118,"y":82,"area":"Rohini","lat":28.7329,"lon":77.1216},
            {"road":"Pitampura Road","x":168,"y":92,"area":"Rohini","lat":28.6994,"lon":77.1376},
            {"road":"Delhi Cantonment Road","x":98,"y":202,"area":"Dwarka","lat":28.5933,"lon":77.1289},
            {"road":"Dwarka Expressway","x":78,"y":272,"area":"Dwarka","lat":28.5728,"lon":77.0600},
            {"road":"Outer Ring Road West","x":168,"y":182,"area":"Central Delhi","lat":28.6272,"lon":77.1465},
            {"road":"GT Road","x":198,"y":122,"area":"Old Delhi","lat":28.6700,"lon":77.2312},
            {"road":"Chandni Chowk","x":238,"y":162,"area":"Old Delhi","lat":28.6506,"lon":77.2306},
            {"road":"Rajpath New Delhi","x":238,"y":242,"area":"Central Delhi","lat":28.6129,"lon":77.2295},
            {"road":"DND Flyway","x":338,"y":232,"area":"Noida Border","lat":28.5676,"lon":77.3011},
            {"road":"Noida Expressway","x":398,"y":262,"area":"Noida Border","lat":28.5353,"lon":77.3210},
            {"road":"Kalkanji Flyover","x":288,"y":322,"area":"South Delhi","lat":28.5367,"lon":77.2538},
            {"road":"Chhatarpur Road","x":228,"y":372,"area":"Gurgaon","lat":28.5009,"lon":77.1672},
            {"road":"Mehrauli-Gurgaon Road","x":198,"y":402,"area":"Gurgaon","lat":28.4892,"lon":77.1312},
            {"road":"Golf Course Road","x":308,"y":402,"area":"Golf Course","lat":28.4595,"lon":77.0836},
            {"road":"NH-8 Junction","x":138,"y":362,"area":"Gurgaon","lat":28.4845,"lon":77.0791},
            {"road":"Southern Peripheral Road","x":308,"y":362,"area":"Golf Course","lat":28.4746,"lon":77.0882},
        ],
        "edges":[
            ["Rohini Flyover","Pitampura Road"],["Pitampura Road","GT Road"],
            ["GT Road","Chandni Chowk"],["Chandni Chowk","Rajpath New Delhi"],
            ["Rajpath New Delhi","DND Flyway"],["DND Flyway","Noida Expressway"],
            ["Outer Ring Road West","Rajpath New Delhi"],
            ["Delhi Cantonment Road","Outer Ring Road West"],
            ["Dwarka Expressway","Delhi Cantonment Road"],
            ["Dwarka Expressway","NH-8 Junction"],
            ["NH-8 Junction","Mehrauli-Gurgaon Road"],
            ["Mehrauli-Gurgaon Road","Chhatarpur Road"],
            ["Chhatarpur Road","Golf Course Road"],
            ["Golf Course Road","Southern Peripheral Road"],
            ["Kalkanji Flyover","Southern Peripheral Road"],
            ["Kalkanji Flyover","DND Flyway"],["Rohini Flyover","Outer Ring Road West"],
        ]
    }
}

# ── SQLite ─────────────────────────────────────────────────────────────────────
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

def init_db():
    with sqlite3.connect(DB_PATH) as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                city TEXT, road TEXT, text TEXT, rating INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now','localtime'))
            )
        """)
        con.commit()

@app.teardown_appcontext
def close_db(e=None):
    db = g.pop("db", None)
    if db: db.close()

# ── ML MODELS ──────────────────────────────────────────────────────────────────
def load_models():
    with open("models/clf.pkl","rb")          as f: clf = pickle.load(f)
    with open("models/reg_cong.pkl","rb")     as f: reg_cong = pickle.load(f)
    with open("models/reg_spd.pkl","rb")      as f: reg_spd = pickle.load(f)
    with open("models/road_le.pkl","rb")      as f: road_le = pickle.load(f)
    with open("models/cluster_data.pkl","rb") as f: cluster_data = pickle.load(f)
    with open("models/patterns.pkl","rb")     as f: patterns = pickle.load(f)
    with open("models/city_stats.pkl","rb")   as f: city_stats = pickle.load(f)
    with open("models/road_stats.pkl","rb")   as f: road_stats = pickle.load(f)
    with open("models/encoders.pkl","rb")     as f: encoders = pickle.load(f)
    return clf, reg_cong, reg_spd, road_le, cluster_data, patterns, city_stats, road_stats, encoders

clf, reg_cong, reg_spd, road_le, cluster_data, patterns, city_stats, road_stats, encoders = load_models()
WEATHER_MAP  = encoders["WEATHER_MAP"]
WEEKDAY_MAP  = encoders["WEEKDAY_MAP"]
CITY_MAP_ENC = encoders["CITY_MAP"]
road_stats_idx = {(r["city"], r["road"]): r for r in road_stats}
cluster_idx    = {(r["city"], r["road"]): r for r in cluster_data}

_df = pd.read_csv("data/traffic_data.csv")
_df["date"] = pd.to_datetime(_df["date"])

def lookup_past(date_str, city, road):
    rows = _df[(_df["date"]==date_str) & (_df["city"]==city) & (_df["road"]==road)]
    if len(rows):
        r = rows.iloc[0]
        return {"congestion":float(r["congestion"]),"speed":float(r["speed"]),
                "weather":r["weather"],"source":"historical"}
    try:
        dt   = pd.to_datetime(date_str)
        same = _df[(_df["city"]==city) & (_df["road"]==road) &
                   (_df["date"].dt.weekday==dt.weekday()) &
                   (_df["date"].dt.month==dt.month)]
        if len(same):
            return {"congestion":round(same["congestion"].mean(),1),
                    "speed":round(same["speed"].mean(),1),
                    "weather":same["weather"].mode()[0],
                    "source":"historical_avg"}
    except: pass
    return None

def make_features(city, road, weekday, is_weekend, is_festival, weather="Clear", month=None):
    if month is None: month = datetime.today().month
    season = 8 if month in [6,7,8,9] else (4 if month in [12,1] else 0)
    try:    road_enc = road_le.transform([road])[0]
    except: road_enc = 0
    return [[CITY_MAP_ENC.get(city,0), road_enc, WEEKDAY_MAP.get(weekday,0),
             int(is_weekend), int(is_festival), WEATHER_MAP.get(weather,0), month, season]]

# Hour-of-day congestion multiplier (relative to daily average)
HOUR_FACTOR = {
    0:0.65, 1:0.55, 2:0.50, 3:0.48, 4:0.52, 5:0.68,
    6:0.85, 7:1.25, 8:1.45, 9:1.35, 10:1.10, 11:1.00,
    12:1.05, 13:1.00, 14:0.95, 15:0.98, 16:1.15, 17:1.40,
    18:1.50, 19:1.35, 20:1.15, 21:0.95, 22:0.80, 23:0.70
}

def apply_hour_factor(congestion, speed, hour):
    if hour is None: return congestion, speed
    h = int(hour) % 24
    f = HOUR_FACTOR.get(h, 1.0)
    return max(0,min(100,round(congestion*f,1))), max(5,min(80,round(speed/max(f,0.5),1)))

def date_context(date_str):
    try:    dt = datetime.strptime(date_str, "%Y-%m-%d")
    except: dt = datetime.today()
    ds = dt.strftime("%Y-%m-%d")
    return {"date_str":ds,"weekday":dt.strftime("%A"),
            "is_weekend":int(dt.weekday()>=5),
            "is_festival":int(ds in FESTIVAL_DATES),
            "month":dt.month,"is_past":dt.date()<date.today()}

def today_context():
    return date_context(datetime.today().strftime("%Y-%m-%d"))

# ── BFS ROUTING ────────────────────────────────────────────────────────────────
def bfs_route(city, start, end):
    graph = ROAD_GRAPH.get(city, {})
    if start not in graph or end not in graph: return None
    if start == end: return [start]
    queue = deque([[start]])
    visited = {start}
    while queue:
        path = queue.popleft()
        for nbr in graph.get(path[-1], []):
            if nbr == end: return path + [nbr]
            if nbr not in visited:
                visited.add(nbr); queue.append(path + [nbr])
    return None

def find_routes_for_areas(city, src_area, dst_area):
    areas = CITY_AREAS.get(city, {})
    src_roads = areas.get(src_area, [])
    dst_roads = areas.get(dst_area, [])
    if not src_roads or not dst_roads: return []
    found, tried = [], set()
    for sr in src_roads:
        for dr in dst_roads:
            if (sr,dr) in tried: continue
            tried.add((sr,dr))
            path = bfs_route(city, sr, dr) or bfs_route(city, dr, sr)
            if path:
                if bfs_route(city, dr, sr) and not bfs_route(city, sr, dr):
                    path = list(reversed(path))
                km = round(max(1.5, len(path)*3.5 + random.uniform(-1.5,2.0)), 1)
                found.append({"roads": path, "km": km})
            if len(found) >= 3: return found
    return found

# ── ADMIN ──────────────────────────────────────────────────────────────────────
@app.route("/admin/login", methods=["GET","POST"])
def admin_login():
    error=""
    if request.method=="POST":
        if request.form.get("username")==ADMIN_USERNAME and request.form.get("password")==ADMIN_PASSWORD:
            session["admin"]=True; return redirect(url_for("admin_dashboard"))
        error="Invalid credentials."
    return render_template("admin_login.html", error=error)

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin",None); return redirect(url_for("admin_login"))

@app.route("/admin")
def admin_dashboard():
    if not session.get("admin"): return redirect(url_for("admin_login"))
    feedbacks = get_db().execute("SELECT * FROM feedback ORDER BY id DESC").fetchall()
    return render_template("admin_dashboard.html", feedbacks=feedbacks)

@app.route("/admin/delete/<int:fid>", methods=["POST"])
def admin_delete(fid):
    if not session.get("admin"): return jsonify({"error":"unauthorized"}),403
    get_db().execute("DELETE FROM feedback WHERE id=?",(fid,)); get_db().commit()
    return redirect(url_for("admin_dashboard"))

# ── PUBLIC API ─────────────────────────────────────────────────────────────────
@app.route("/")
def index(): return render_template("index.html")

@app.route("/api/today")
def api_today():
    ctx=today_context(); results=[]
    for city in CITIES:
        cw=get_weather(city,ctx["month"])["condition"]; roads=[]
        for road in ROADS[city]:
            feat=make_features(city,road,ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],cw,ctx["month"])
            roads.append({"road":road,"congestion":round(float(reg_cong.predict(feat)[0]),1),
                          "speed":round(float(reg_spd.predict(feat)[0]),1)})
        results.append({"city":city,"avg_congestion":round(np.mean([r["congestion"] for r in roads]),1),
                        "avg_speed":round(np.mean([r["speed"] for r in roads]),1),"roads":roads})
    return jsonify({"context":ctx,"cities":results})

@app.route("/api/top_roads")
def api_top_roads():
    ctx=today_context(); all_roads=[]
    for city in CITIES:
        cw=get_weather(city,ctx["month"])["condition"]
        for road in ROADS[city]:
            feat=make_features(city,road,ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],cw,ctx["month"])
            all_roads.append({"road":road,"city":city,
                               "congestion":round(float(reg_cong.predict(feat)[0]),1),
                               "speed":round(float(reg_spd.predict(feat)[0]),1)})
    all_roads.sort(key=lambda x:x["congestion"],reverse=True)
    return jsonify({"worst":all_roads[:10],"best":all_roads[-10:][::-1]})

@app.route("/api/road_stats")
def api_road_stats():
    city,road=request.args.get("city",""),request.args.get("road","")
    ctx=today_context(); cw=get_weather(city,ctx["month"])["condition"]
    hist=road_stats_idx.get((city,road))
    feat=make_features(city,road,ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],cw,ctx["month"])
    tc=round(float(reg_cong.predict(feat)[0]),1); ts=round(float(reg_spd.predict(feat)[0]),1)
    rk=int(clf.predict(feat)[0]); ci=cluster_idx.get((city,road),{})
    pc=next((c for c in city_stats if c["city"]==city),{}); ph=pc.get("peak_hour",9)
    return jsonify({"road":road,"city":city,
                    "hist_congestion":hist["avg_congestion"] if hist else tc,
                    "hist_speed":hist["avg_speed"] if hist else ts,
                    "today_congestion":tc,"today_speed":ts,
                    "risk":["Low","Medium","High"][rk],"zone":ci.get("cluster",1),
                    "peak_hour":f"{ph}-{ph+1} {'AM' if ph<12 else 'PM'}"})

@app.route("/api/predict/all", methods=["POST"])
def api_predict_all():
    d=request.json
    city,road,date_str=d.get("city",""),d.get("road",""),d.get("date","")
    hour=d.get("hour",None); minute=int(d.get("minute",0))
    ctx=date_context(date_str) if date_str else today_context()
    cw=get_weather(city,ctx["month"]); weather=cw["condition"]
    source="model"; cong=spd=None
    if ctx.get("is_past") and date_str:
        past=lookup_past(date_str,city,road)
        if past:
            cong=past["congestion"]; spd=past["speed"]
            weather=past.get("weather",weather); source=past["source"]
    feat=make_features(city,road,ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],weather,ctx["month"])
    if cong is None:
        cong=max(0,min(100,round(float(reg_cong.predict(feat)[0]),1)))
        spd=max(5,min(80,round(float(reg_spd.predict(feat)[0]),1)))
    rk=int(clf.predict(feat)[0])
    conf=round(float(max(clf.predict_proba(feat)[0]))*100,1) if source=="model" else 95.0
    if hour is not None: cong,spd=apply_hour_factor(cong,spd,int(hour))
    time_str=f"{int(hour):02d}:{minute:02d}" if hour is not None else "All Day"
    return jsonify({"congestion":cong,"speed":spd,"risk":["Low","Medium","High"][rk],
                    "confidence":conf,"weather":weather,"temp_c":cw["temp_c"],
                    "weekday":ctx["weekday"],"is_festival":ctx["is_festival"],
                    "source":source,"date":date_str or ctx["date_str"],"time":time_str})

@app.route("/api/weather")
def api_weather():
    city=request.args.get("city","Bangalore")
    month=int(request.args.get("month",datetime.today().month))
    return jsonify(get_weather(city,month))

@app.route("/api/weather_impact")
def api_weather_impact():
    city=request.args.get("city","Bangalore"); ctx=today_context()
    cw=get_weather(city,ctx["month"]); condition=cw["condition"]; results=[]
    for road in ROADS.get(city,[]):
        fb=make_features(city,road,ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],"Clear",ctx["month"])
        fw=make_features(city,road,ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],condition,ctx["month"])
        bc=round(float(reg_cong.predict(fb)[0]),1); bs=round(float(reg_spd.predict(fb)[0]),1)
        wc=round(float(reg_cong.predict(fw)[0]),1); ws=round(float(reg_spd.predict(fw)[0]),1)
        results.append({"road":road,"city":city,"base_congestion":bc,"base_speed":bs,
                         "weather_congestion":wc,"weather_speed":ws,
                         "impact":round(wc-bc,1),"condition":condition,"temp_c":cw["temp_c"]})
    results.sort(key=lambda x:x["impact"],reverse=True)
    return jsonify({"city":city,"condition":condition,"temp_c":cw["temp_c"],"roads":results})

@app.route("/api/route_compare", methods=["POST"])
def api_route_compare():
    d=request.json
    city=d.get("city",""); src_area=d.get("source",""); dst_area=d.get("destination","")
    date_str=d.get("date",""); hour=d.get("hour",None); minute=int(d.get("minute",0))
    ctx=date_context(date_str) if date_str else today_context()
    cw=get_weather(city,ctx["month"])["condition"]
    routes=find_routes_for_areas(city,src_area,dst_area)
    if not routes:
        areas=CITY_AREAS.get(city,{}); src_rds=areas.get(src_area,[]); dst_rds=areas.get(dst_area,[])
        if src_rds and dst_rds:
            cr=ROADS.get(city,[]); si=cr.index(src_rds[0]) if src_rds[0] in cr else 0
            di=cr.index(dst_rds[0]) if dst_rds[0] in cr else len(cr)-1
            lo,hi=min(si,di),max(si,di); seg=cr[lo:hi+1] if hi>lo else [src_rds[0],dst_rds[-1]]
            km=round(abs(di-si)*3.2+random.uniform(1,4),1)
            alt=list(dict.fromkeys([src_rds[0]]+cr[max(0,lo-1):lo]+cr[hi+1:min(len(cr),hi+3)]+[dst_rds[-1]]))
            routes=[{"roads":seg,"km":km},{"roads":alt,"km":round(km*1.18,1)}]
        else:
            return jsonify({"error":"No route found between selected areas"}),404
    results=[]
    for route in routes:
        rl=[r for r in route["roads"] if r in ROADS.get(city,[])] or route["roads"][:2]
        preds=[]
        for road in rl:
            feat=make_features(city,road,ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],cw,ctx["month"])
            c=round(float(reg_cong.predict(feat)[0]),1); s=round(float(reg_spd.predict(feat)[0]),1)
            if hour is not None: c,s=apply_hour_factor(c,s,int(hour))
            rk=int(clf.predict(feat)[0])
            preds.append({"road":road,"congestion":c,"speed":s,"risk":["Low","Medium","High"][rk]})
        ac=round(np.mean([p["congestion"] for p in preds]),1)
        as_=round(np.mean([p["speed"] for p in preds]),1)
        mid=make_features(city,rl[len(rl)//2],ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],cw,ctx["month"])
        rk=int(clf.predict(mid)[0])
        results.append({"roads":preds,"km":route["km"],"avg_congestion":ac,"avg_speed":as_,
                        "risk":["Low","Medium","High"][rk],"eta_min":int(route["km"]/max(as_,5)*60)})
    results.sort(key=lambda x:x["avg_congestion"])
    labels=["Best Route","Alternative","Avoid if Possible"]
    for i,r in enumerate(results): r["rank"]=i+1; r["label"]=labels[min(i,2)]
    time_str=f"{int(hour):02d}:{minute:02d}" if hour is not None else "Now"
    return jsonify({"source":src_area,"destination":dst_area,"city":city,
                    "routes":results,"date":date_str or ctx["date_str"],"time":time_str})

@app.route("/api/areas")
def api_areas():
    city=request.args.get("city","")
    return jsonify({"areas":list(CITY_AREAS.get(city,{}).keys())})

@app.route("/api/patterns")
def api_patterns():
    return jsonify({"patterns":patterns,"total_records":70224})

@app.route("/api/hourly")
def api_hourly():
    city=request.args.get("city","all"); ctx=today_context()
    he=[-30,-35,-38,-36,-32,-20,-5,15,30,25,15,8,5,3,5,10,15,28,32,20,5,-10,-20,-28]
    rep={"Mumbai":"Western Express Highway","Delhi":"Noida Expressway",
         "Bangalore":"Marathahalli Bridge","Chennai":"Anna Salai","Kolkata":"Park Circus Intersection"}
    if city=="all":
        hourly=[]
        for h in range(24):
            vals=[]
            for c,road in rep.items():
                cw=get_weather(c,ctx["month"])["condition"]
                feat=make_features(c,road,ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],cw,ctx["month"])
                vals.append(max(0,min(100,float(reg_cong.predict(feat)[0])+he[h]*0.35)))
            hourly.append(round(np.mean(vals),1))
    else:
        road=rep.get(city,"Marathahalli Bridge"); cw=get_weather(city,ctx["month"])["condition"]
        hourly=[round(max(0,min(100,float(reg_cong.predict(make_features(city,road,ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],cw,ctx["month"]))[0])+he[h]*0.35)),1) for h in range(24)]
    return jsonify({"city":city,"hourly":hourly})

@app.route("/api/search")
def api_search():
    q=request.args.get("q","").lower().strip()
    if not q or len(q)<2: return jsonify({"results":[]})
    ctx=today_context(); results=[]
    for city in CITIES:
        cw=get_weather(city,ctx["month"])["condition"]
        if q in city.lower():
            preds=[round(float(reg_cong.predict(make_features(city,r,ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],cw,ctx["month"]))[0]),1) for r in ROADS[city]]
            results.append({"type":"city","city":city,"avg_congestion":round(np.mean(preds),1),"road_count":len(preds)})
        for road in ROADS[city]:
            if q in road.lower():
                hist=road_stats_idx.get((city,road),{})
                feat=make_features(city,road,ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],cw,ctx["month"])
                tc=round(float(reg_cong.predict(feat)[0]),1); ts=round(float(reg_spd.predict(feat)[0]),1)
                rk=int(clf.predict(feat)[0]); ci=cluster_idx.get((city,road),{})
                results.append({"type":"road","city":city,"road":road,"congestion":tc,"speed":ts,
                                 "hist_congestion":hist.get("avg_congestion",tc),
                                 "risk":["Low","Medium","High"][rk],
                                 "zone":["Low","Moderate","High"][ci.get("cluster",1)]})
    return jsonify({"results":results[:25]})

@app.route("/api/city_map")
def api_city_map():
    city=request.args.get("city","Bangalore"); ctx=today_context()
    cw=get_weather(city,ctx["month"])["condition"]
    data=dict(CITY_MAP_DATA.get(city,{}))
    if "nodes" in data:
        enriched=[]
        for node in data["nodes"]:
            n=dict(node); feat=make_features(city,n["road"],ctx["weekday"],ctx["is_weekend"],ctx["is_festival"],cw,ctx["month"])
            n["congestion"]=round(float(reg_cong.predict(feat)[0]),1)
            n["speed"]=round(float(reg_spd.predict(feat)[0]),1)
            n["risk"]=["Low","Medium","High"][int(clf.predict(feat)[0])]
            enriched.append(n)
        data["nodes"]=enriched
    return jsonify(data)

@app.route("/api/feedback", methods=["POST"])
def api_feedback():
    d=request.json; city,road,text=d.get("city",""),d.get("road",""),d.get("text","").strip()
    rating=int(d.get("rating",0))
    if not city or not road or not text: return jsonify({"status":"error"}),400
    db=get_db(); db.execute("INSERT INTO feedback(city,road,text,rating) VALUES(?,?,?,?)",(city,road,text,rating)); db.commit()
    return jsonify({"status":"ok","message":"Feedback received. Thank you!"})

@app.route("/api/roads")
def api_roads():
    city=request.args.get("city","")
    return jsonify({"roads":ROADS.get(city,[])})

with app.app_context(): init_db()

if __name__=="__main__":
    app.run(debug=True,port=5000)