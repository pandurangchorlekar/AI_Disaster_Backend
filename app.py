from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
from math import radians, sin, cos, sqrt, atan2

app = Flask(__name__)
CORS(app)

WEATHER_API_KEY = "cb5eab1352b276cc73182ea4758e8904"

# ---------------- Relief Centers DB ----------------
relief_centers = {
    "mangalore": [
        {"name": "Town Hall Shelter", "lat": 12.8703, "lng": 74.8806},
        {"name": "Govt School Relief Center", "lat": 12.9156, "lng": 74.8560}
    ],
    "mumbai": [
        {"name": "Bandra Relief Camp", "lat": 19.0544, "lng": 72.8402},
        {"name": "Andheri Govt Shelter", "lat": 19.1197, "lng": 72.8468}
    ],
    "delhi": [
        {"name": "AIIMS Camp", "lat": 28.5667, "lng": 77.2100},
        {"name": "Red Cross Shelter", "lat": 28.6139, "lng": 77.2090}
    ],
    "bangalore": [
        {"name": "Koramangala Stadium", "lat": 12.9352, "lng": 77.6245},
        {"name": "Whitefield Govt Shelter", "lat": 12.9698, "lng": 77.7500}
    ],
    "chennai": [
        {"name": "T Nagar Relief Camp", "lat": 13.0418, "lng": 80.2337},
        {"name": "Chennai Trade Center", "lat": 13.0103, "lng": 80.2167}
    ],
    "hyderabad": [
        {"name": "Gachibowli Stadium", "lat": 17.4401, "lng": 78.3489},
        {"name": "Secunderabad Relief Center", "lat": 17.4399, "lng": 78.4983}
    ]
}

# ---------------- CITY ALIAS MAPPING ----------------
city_aliases_kn = {
    "ಬೆಂಗಳೂರು": "Bengaluru",
    "ಮಂಗಳೂರು": "Mangalore",
}

city_aliases_hi = {
    "दिल्ली": "Delhi",
    "मुंबई": "Mumbai",
    "बेंगलुरु": "Bengaluru",
    "चेन्नई": "Chennai",
    "कोलकाता": "Kolkata"
}

# ---------------- LANGUAGE DETECTION ----------------
def detect_language(text):
    for c in text:
        if '\u0C80' <= c <= '\u0CFF':
            return "kn"
        if '\u0900' <= c <= '\u097F':
            return "hi"
    return "en"

# ---------------- STOPWORDS CLEANING ----------------
stopwords_hi = ["का", "की", "के", "में", "बताओ", "बताइए", "बताओगे", "है", "कैसा"]
stopwords_kn = ["ನಲ್ಲಿ", "ಹೇಗಿದೆ", "ತೋರಿಸಿ", "ಬೇಡ", "ಮಾಹಿತಿ"]

# ---------------- CHAT ----------------
@app.route("/chat", methods=["POST"])
def chat():
    user_message = request.json.get("message", "").lower().strip()
    lang = detect_language(user_message)

    # ---------------- EMERGENCY ----------------
    if any(x in user_message for x in ["help", "emergency", "sos", "ತುರ್ತು", "मदद", "आपात"]):
        emergency_map = {
            "en": "🚨 Emergency Numbers:\n108 Ambulance\n100 Police\n101 Fire\n112 National",
            "hi": "🚨 आपातकालीन नंबर:\n108 एंबुलेंस\n100 पुलिस\n101 फायर\n112 राष्ट्रीय",
            "kn": "🚨 ತುರ್ತು ಸಂಖ್ಯೆಗಳು:\n108 ಆಂಬುಲೆನ್ಸ್\n100 ಪೊಲೀಸ್\n101 ಅಗ್ನಿಶಾಮಕ\n112 ರಾಷ್ಟ್ರೀಯ"
        }
        return jsonify({"message": emergency_map[lang], "showEmergency": True})

    # ---------------- WEATHER ----------------
    if any(x in user_message for x in ["weather", "मौसम", "बारिश", "तापमान", "ಹವಾಮಾನ"]):
        words = user_message.split()

        if lang == "hi":
            words = [w for w in words if w not in stopwords_hi]
        if lang == "kn":
            words = [w for w in words if w not in stopwords_kn]

        city = words[0] if words else ""
        city_api = city_aliases_hi.get(city, city_aliases_kn.get(city, city))

        url = f"http://api.openweathermap.org/data/2.5/weather?q={city_api}&appid={WEATHER_API_KEY}&units=metric"
        data = requests.get(url).json()

        if data.get("cod") != 200:
            return jsonify({"message": "⚠ शहर नहीं मिला / City not found"})

        temp = data["main"]["temp"]
        desc = data["weather"][0]["description"]

        output = {
            "en": f"Weather in {city}: {temp}°C, {desc}",
            "hi": f"{city} का मौसम: {temp}°C, {desc}",
            "kn": f"{city} ಹವಾಮಾನ: {temp}°C, {desc}"
        }
        return jsonify({"message": output[lang]})

    # ---------------- RELIEF CENTER ----------------
    if any(x in user_message for x in ["relief", "केंद्र", "ಸಹಾಯ", "ಶೆಲ್ಟರ್"]):
        for city, centers in relief_centers.items():
            if city in user_message:
                return jsonify({
                    "message": f"Relief centers in {city.title()}",
                    "relief_centers": centers
                })

        return jsonify({"message": "⚠ No relief center found", "relief_centers": []})

    return jsonify({"message": user_message})

# ---------------- GPS NEAREST RELIEF ----------------
@app.route("/nearest_relief", methods=["POST"])
def nearest_relief():
    data = request.json
    user_lat = data.get("lat")
    user_lng = data.get("lng")

    nearest = None
    min_dist = float("inf")

    for city, centers in relief_centers.items():
        for c in centers:
            dlat = radians(c["lat"] - user_lat)
            dlon = radians(c["lng"] - user_lng)
            a = sin(dlat/2)**2 + cos(radians(user_lat))*cos(radians(c["lat"]))*sin(dlon/2)**2
            d = 6371 * 2 * atan2(sqrt(a), sqrt(1-a))
            if d < min_dist:
                min_dist = d
                nearest = c

    return jsonify({
        "message": f"Nearest Center: {nearest['name']} ({round(min_dist,2)} km)",
        "relief_centers": [nearest]
    })

# ---------------- ADMIN ADD CENTER ----------------
@app.route("/add_center", methods=["POST"])
def add_center():
    data = request.json
    city = data.get("city").lower()
    name = data.get("name")
    lat = float(data.get("lat"))
    lng = float(data.get("lng"))

    if city not in relief_centers:
        relief_centers[city] = []

    relief_centers[city].append({"name": name, "lat": lat, "lng": lng})
    return jsonify({"message": f"Added to {city.title()}"})


# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)
