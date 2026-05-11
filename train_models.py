"""
Train ML models on traffic dataset:
1. Classification  → Risk level (Low/Medium/High) — RandomForestClassifier
2. Regression      → Congestion value — GradientBoostingRegressor
3. Regression      → Speed value — GradientBoostingRegressor
4. Clustering      → Zone assignment (K-Means, k=3)
Also mines association-rule-style patterns from data.
"""
import pandas as pd
import numpy as np
import pickle, os
from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegressor
from sklearn.cluster import KMeans
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, mean_absolute_error

os.makedirs("models", exist_ok=True)

print("Loading data...")
df = pd.read_csv("data/traffic_data.csv")
print(f"Rows: {len(df):,}")

# ─── FEATURE ENGINEERING ────────────────────────────────────────────────────
WEATHER_MAP  = {"Clear": 0, "Overcast": 1, "Windy": 2, "Fog": 3, "Rain": 4}
WEEKDAY_MAP  = {"Monday":0,"Tuesday":1,"Wednesday":2,"Thursday":3,
                "Friday":4,"Saturday":5,"Sunday":6}
CITY_MAP     = {"Bangalore":0,"Chennai":1,"Delhi":2,"Kolkata":3,"Mumbai":4}

df["weather_enc"] = df["weather"].map(WEATHER_MAP)
df["weekday_enc"] = df["weekday"].map(WEEKDAY_MAP)
df["city_enc"]    = df["city"].map(CITY_MAP)

# Road encoder
road_le = LabelEncoder()
df["road_enc"] = road_le.fit_transform(df["road"])

# Risk label
def risk_label(c):
    if c >= 60: return 2   # High
    if c >= 30: return 1   # Medium
    return 0               # Low

df["risk"] = df["congestion"].apply(risk_label)

FEATURES = ["city_enc","road_enc","weekday_enc","is_weekend","is_festival",
            "weather_enc","month","season_factor"]

X = df[FEATURES].values
y_risk = df["risk"].values
y_cong = df["congestion"].values
y_spd  = df["speed"].values

X_tr, X_te, yR_tr, yR_te, yC_tr, yC_te, yS_tr, yS_te = train_test_split(
    X, y_risk, y_cong, y_spd, test_size=0.15, random_state=42)

# ─── 1. CLASSIFICATION — Risk level ─────────────────────────────────────────
print("Training classifier (risk)...")
clf = RandomForestClassifier(n_estimators=120, max_depth=12, n_jobs=-1, random_state=42)
clf.fit(X_tr, yR_tr)
acc = accuracy_score(yR_te, clf.predict(X_te))
print(f"  Classifier accuracy: {acc:.3f}")

# ─── 2. REGRESSION — Congestion ─────────────────────────────────────────────
print("Training regressor (congestion)...")
reg_cong = GradientBoostingRegressor(n_estimators=150, max_depth=5, learning_rate=0.08, random_state=42)
reg_cong.fit(X_tr, yC_tr)
mae_c = mean_absolute_error(yC_te, reg_cong.predict(X_te))
print(f"  Congestion MAE: {mae_c:.2f}")

# ─── 3. REGRESSION — Speed ──────────────────────────────────────────────────
print("Training regressor (speed)...")
reg_spd = GradientBoostingRegressor(n_estimators=150, max_depth=5, learning_rate=0.08, random_state=42)
reg_spd.fit(X_tr, yS_tr)
mae_s = mean_absolute_error(yS_te, reg_spd.predict(X_te))
print(f"  Speed MAE: {mae_s:.2f}")

# ─── 4. CLUSTERING — Road zones ─────────────────────────────────────────────
print("Clustering roads into zones...")
road_agg = df.groupby(["city","road","road_enc"]).agg(
    avg_congestion=("congestion","mean"),
    avg_speed=("speed","mean"),
    std_congestion=("congestion","std")
).reset_index()

scaler = StandardScaler()
Xc = scaler.fit_transform(road_agg[["avg_congestion","avg_speed","std_congestion"]])
km = KMeans(n_clusters=3, random_state=42, n_init=10)
road_agg["cluster"] = km.fit_predict(Xc)

# Re-label clusters: 0=Low, 1=Medium, 2=High based on mean congestion
cluster_means = road_agg.groupby("cluster")["avg_congestion"].mean().sort_values()
remap = {old: new for new, old in enumerate(cluster_means.index)}
road_agg["cluster"] = road_agg["cluster"].map(remap)

cluster_data = road_agg[["city","road","avg_congestion","avg_speed","cluster"]].copy()
cluster_data["avg_congestion"] = cluster_data["avg_congestion"].round(1)
cluster_data["avg_speed"]      = cluster_data["avg_speed"].round(1)

# ─── 5. PATTERNS (association rules mined from data) ─────────────────────────
print("Mining patterns...")
patterns = []

conditions = [
    ("Rain", "Monday"),
    ("Fog",  "weekday"),
    ("festival", "weekend"),
    ("Rain", "Kolkata"),
    ("Clear", "Sunday"),
    ("Windy", "Delhi"),
    ("Overcast", "Mumbai"),
    ("Clear", "Chennai"),
    ("festival", "Fog"),
    ("weekend", "Bangalore"),
]

for cond in conditions:
    a, b = cond
    mask = pd.Series([True]*len(df))
    if a == "Rain":      mask &= df["weather"] == "Rain"
    elif a == "Fog":     mask &= df["weather"] == "Fog"
    elif a == "festival":mask &= df["is_festival"] == 1
    elif a == "Clear":   mask &= df["weather"] == "Clear"
    elif a == "Overcast":mask &= df["weather"] == "Overcast"
    elif a == "Windy":   mask &= df["weather"] == "Windy"
    elif a == "weekend": mask &= df["is_weekend"] == 1

    if b == "Monday":    mask &= df["weekday"] == "Monday"
    elif b == "weekday": mask &= df["is_weekend"] == 0
    elif b == "weekend": mask &= df["is_weekend"] == 1
    elif b == "Sunday":  mask &= df["weekday"] == "Sunday"
    elif b == "Fog":     mask &= df["weather"] == "Fog"
    elif b == "Kolkata": mask &= df["city"] == "Kolkata"
    elif b == "Delhi":   mask &= df["city"] == "Delhi"
    elif b == "Mumbai":  mask &= df["city"] == "Mumbai"
    elif b == "Chennai": mask &= df["city"] == "Chennai"
    elif b == "Bangalore": mask &= df["city"] == "Bangalore"

    sub = df[mask]
    if len(sub) < 50: continue
    support = round(len(sub)/len(df)*100, 1)
    high = (sub["risk"] == 2).sum()
    med  = (sub["risk"] == 1).sum()
    low  = (sub["risk"] == 0).sum()
    dominant = 2 if high >= med and high >= low else (1 if med >= low else 0)
    outcome_map = {2: "High Congestion", 1: "Medium Congestion", 0: "Low Congestion"}
    if dominant == 2 and high / len(sub) > 0.4:
        conf = round(high/len(sub)*100, 1)
    elif dominant == 1:
        conf = round(med/len(sub)*100, 1)
    else:
        conf = round(low/len(sub)*100, 1)
    level_map = {2: "high", 1: "med", 0: "low"}
    lbl_a = a.replace("festival","Festival Day").replace("weekend","Weekend").title()
    lbl_b = b.replace("weekday","Weekday").title()
    patterns.append({
        "cond": f"{lbl_a} + {lbl_b}",
        "outcome": outcome_map[dominant],
        "support": support,
        "conf": conf,
        "level": level_map[dominant]
    })

patterns.sort(key=lambda x: x["conf"], reverse=True)
patterns = patterns[:12]

# ─── 6. CITY + ROAD AGGREGATE STATS ─────────────────────────────────────────
city_stats = df.groupby("city").agg(
    avg_congestion=("congestion","mean"),
    avg_speed=("speed","mean"),
    peak_hour=("peak_hour","median")
).round(1).reset_index()
city_stats["peak_hour"] = city_stats["peak_hour"].astype(int)

road_stats = df.groupby(["city","road"]).agg(
    avg_congestion=("congestion","mean"),
    avg_speed=("speed","mean")
).round(1).reset_index()

# ─── SAVE ALL ────────────────────────────────────────────────────────────────
with open("models/clf.pkl","wb")        as f: pickle.dump(clf, f)
with open("models/reg_cong.pkl","wb")   as f: pickle.dump(reg_cong, f)
with open("models/reg_spd.pkl","wb")    as f: pickle.dump(reg_spd, f)
with open("models/road_le.pkl","wb")    as f: pickle.dump(road_le, f)
with open("models/cluster_data.pkl","wb") as f: pickle.dump(cluster_data.to_dict("records"), f)
with open("models/patterns.pkl","wb")   as f: pickle.dump(patterns, f)
with open("models/city_stats.pkl","wb") as f: pickle.dump(city_stats.to_dict("records"), f)
with open("models/road_stats.pkl","wb") as f: pickle.dump(road_stats.to_dict("records"), f)
with open("models/encoders.pkl","wb")   as f:
    pickle.dump({"WEATHER_MAP": WEATHER_MAP, "WEEKDAY_MAP": WEEKDAY_MAP,
                 "CITY_MAP": CITY_MAP, "FEATURES": FEATURES}, f)
with open("models/hourly_df.pkl","wb")  as f:
    hourly = df.groupby(["city","month"])["congestion"].mean().reset_index()
    pickle.dump(hourly.to_dict("records"), f)

print("\n✅ All models & data saved to models/")
print(f"  Patterns mined: {len(patterns)}")
print(f"  Cluster sample:\n{cluster_data.head(6).to_string()}")
