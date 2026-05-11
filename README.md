🚦 Introducing TrafficIND — A Predictive Traffic Congestion Forecasting System for India
After weeks of research, data processing, and development, our team is proud to present TrafficIND — a full-stack intelligent traffic analytics dashboard built for India's 5 major cities: Bangalore, Mumbai, Delhi, Chennai, and Kolkata.
This isn't just a data visualization tool. It's a complete end-to-end system that uses Machine Learning models trained on 70,000+ real traffic records to predict congestion, compare routes, analyse weather impact, and forecast road conditions — all in one unified dashboard.

🔍 What does TrafficIND do?
📍 Today's Traffic Prediction
The dashboard loads real-time congestion forecasts for every monitored road across all 5 cities — the moment you open it. Each city card shows the average congestion index, average speed, and risk level (Low / Medium / High). Clicking any city expands an interactive OpenStreetMap panel with color-coded road markers — Red for High congestion, Teal for Medium, and Green for Low — so you can visually understand traffic density across the city's road network at a glance.
📊 Top 10 Worst & Best Roads — Today
A horizontally scrollable ranked list shows the 10 most congested and 10 fastest roads across all cities right now — ranked like a leaderboard with congestion index, speed, and risk badge. This helps commuters and city planners instantly identify which roads to avoid and which corridors are flowing freely.
⏰ Peak Hours Graph with Hover Tooltip
An interactive line graph visualises hourly congestion patterns across the full 24-hour cycle. When you move your cursor over any point on the graph, a live tooltip appears showing the exact hour and congestion value — so you can identify morning peaks (around 8–9 AM), evening rush hours (6–7 PM), and off-peak windows for stress-free travel. The graph can be filtered by individual city or viewed for all cities combined.
🏙️ City Comparison Bar Chart
A dynamic bar chart compares all 5 cities side by side — toggle between Congestion Index and Average Speed — making it easy to rank cities by traffic severity and understand which urban centers are most affected on any given day.
🔮 Future Prediction (Date + Time)
Select any city, any road, any future date — and now any specific hour and minute — and the ML model predicts the expected congestion, average speed, risk level, and model confidence percentage. For past dates, the system fetches actual historical records from the dataset for 100% accuracy. For future dates, it uses a trained Random Forest classifier and regression models to estimate conditions. Weather and festival flags are automatically factored into every prediction.
🗺️ Route Comparator — Area to Area with OpenStreetMap
One of the most powerful features. Instead of comparing raw road names, users now select real place names and areas — like Hebbal to Koramangala in Bangalore, or Borivali to Colaba in Mumbai — and the system uses Bidirectional BFS graph traversal to find all possible routes between those areas through the road network. Each route is ranked as Best Route, Alternative, or Avoid — with distance in km, average congestion, average speed, and estimated travel time in minutes displayed for each. Below the route cards, a live OpenStreetMap renders all city roads as a network, highlights each route in a different color (Green = Best, Teal = Alternative, Red = Avoid), and places start and end markers — giving a Google Maps-like visual experience. You can also select a specific date and time to see how congestion will differ for your planned journey.
🌦️ Weather Impact Analysis
Select any city and the dashboard analyses how today's actual weather condition — Clear, Rain, Fog, Windy, or Overcast — affects every road compared to baseline clear-weather predictions. Each road card shows before/after congestion and speed values, with a color-coded impact badge showing how much worse (or better) the weather makes traffic. The weather engine is correctly calibrated city-by-city — Chennai uses Northeast monsoon patterns, Delhi uses winter fog and summer heat cycles, Mumbai and Kolkata follow SW monsoon seasonality — making predictions realistic and city-specific.
🧠 Traffic Pattern Discovery
Patterns mined from 70,000+ historical records are displayed as human-readable rules — showing which combinations of weekday, weather, season, and festival flags lead to high or low congestion — with support and confidence percentages. This gives data-driven insights into when and why traffic surges happen.
⭐ Community Feedback System
Users can submit real-world feedback for any road in any city — select the city, road, rate their experience with a star rating, and describe what they observed. All feedback is stored in SQLite and accessible through a secure admin panel — helping ground-truth the ML predictions with live community reports.
🔎 Live Search with Smart Dropdown
A search bar at the top lets users instantly find any city or road — results appear in a smart dropdown with congestion index, speed, risk badge, historical average, and zone classification — all without leaving the page.
🔔 Live Alert Ticker
A scrolling ticker at the top of the dashboard continuously broadcasts the worst and best roads across all cities — keeping users informed at all times like a live traffic news feed.

⚙️ What's powering it under the hood?
🐍 Python + Flask — REST API backend serving all prediction and data endpoints
🤖 Scikit-learn — Random Forest Classifier for risk level + Regression models for congestion & speed
🗃️ SQLite — Feedback storage and admin panel
🗺️ Leaflet.js + OpenStreetMap — Interactive real-coordinate maps with markers, polylines, and popups
📦 Pandas + NumPy — Data processing, historical lookups, and feature engineering
🔁 BFS Graph Algorithm — Custom bidirectional route-finding through city road networks
☁️ Offline Weather Engine — Seasonally calibrated weather model for all 5 cities
🌐 Vanilla JS — Frontend interactions, live search, graph rendering, and API integration
🔐 Admin Panel — Secure login to manage and delete community feedback

💡 Who benefits from TrafficIND?
🚗 Daily Commuters — Know which route to take before leaving home, at any hour of the day
🏢 City Planners & Authorities — Identify chronically congested corridors and plan infrastructure improvements
📦 Logistics & Delivery Companies — Optimise delivery routes by time of day and predicted road conditions
🌧️ Weather-sensitive Travellers — Understand exactly how rain, fog, or heat will affect their journey
📱 Urban Mobility Researchers — Access pattern-mined insights from 70,000+ records for analysis

👨‍💻 Built by:
M. Saran Raja (24BAD058) · M. Preetish (24BAD053) · B. Lawrance Andrew Selvam (24BAD047)

This project taught us how to bridge the gap between raw data, machine learning, and real-world usability — building something that doesn't just predict numbers but actually helps people make smarter travel decisions every day. 🚀
If you're working on smart city solutions, urban mobility, or ML-powered dashboards — let's connect!

#TrafficPrediction #MachineLearning #Flask #Python #OpenStreetMap #DataScience #SmartCity #UrbanMobility #FullStackDevelopment #RandomForest #LeafletJS #WebDevelopment #AIForGood #StudentProject #BuildInPublic #Indiatech #DataEngineering #ComputerScience #Innovation #TechForIndia
