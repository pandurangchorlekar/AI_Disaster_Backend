from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
from math import radians, sin, cos, sqrt, atan2
import os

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
        {"name": "Koramangala Indoor Stadium Relief Camp", "lat": 12.9352, "lng": 77.6245},
        {"name": "Whitefield Gov Hospital Shelter", "lat": 12.9698, "lng": 77.7500}
    ],
    "chennai": [
        {"name": "Chennai Trade Center Shelter", "lat": 13.0103, "lng": 80.2167},
        {"name": "T Nagar Relief Camp", "lat": 13.0418, "lng": 80.2337}
    ],
    "hyderabad": [
        {"name": "Gachibowli Stadium Shelter", "lat": 17.4401, "lng": 78.3489},
        {"name": "Secunderabad Govt Relief Center", "lat": 17.4399, "lng": 78.4983}
    ]
}

# ---------------- CITY ALIAS MAPPING FOR API ----------------
city_aliases_kn = {
    "ಬೆಂಗಳೂರು": "Bengaluru",
    "ಬ್ಯಾಂಗಳೂರು": "Bengaluru",
    "ಮಂಗಳೂರು": "Mangalore",
    "ಮೈಸೂರು": "Mysore",
}

city_aliases_hi = {
    "दिल्ली": "Delhi",
    "मुंबई": "Mumbai",
    "कोलकाता": "Kolkata",
    "चेन्नई": "Chennai",
    "बेंगलुरु": "Bengaluru",
}

# English alias (for spellings like belagavi)
city_aliases_en = {
    "belagavi": "Belgaum",
    "bangalore": "Bengaluru",
    "mangalore": "Mangalore",
    "delhi": "Delhi",
    "mumbai": "Mumbai"
}

# ---------------- LANGUAGE DETECTION ----------------
def detect_language(text: str) -> str:
    for ch in text:
        if '\u0C80' <= ch <= '\u0CFF':
            return "kn"
        if '\u0900' <= ch <= '\u097F':
            return "hi"
    return "en"

# ---------------- KEYWORDS & STOPWORDS ----------------
weather_keywords = ["weather", "मौसम", "बारिश", "तापमान", "ಹವಾಮಾನ"]

stopwords_hi = ["का", "की", "के", "में", "बताओ", "बताइए", "बताओगे", "है", "कैसा"]
stopwords_kn = ["ನಲ್ಲಿ", "ಹೇಗಿದೆ", "ತೋರಿಸಿ", "ಬೇಡ", "ಮಾಹಿತಿ"]

# ---------------- SIMPLE KEYWORD MAP FOR EMERGENCY / RELIEF ----------------
keyword_map = {
    "ಹವಾಮಾನ": "weather", "ಮಳೆ": "weather",
    "मौसम": "weather", "बारिश": "weather", "तापमान": "weather",
    "राहत": "relief", "केंद्र": "relief",
    "help": "emergency", "emergency": "emergency", "sos": "emergency",
    "ನನಗೆ": "emergency", "ತುರ್ತು": "emergency",
    "मदद": "emergency", "आपात": "emergency"
}


@app.route("/")
def home():
    return "AI Disaster Backend is running ✅"


# ---------------- CHAT ROUTE ----------------
@app.route("/chat", methods=["POST"])
def chat():
    user_message = request.json.get("message", "").lower().strip()
    lang = detect_language(user_message)

    # Keyword replacement for emergency/relief words
    for local, eng in keyword_map.items():
        if local in user_message:
            user_message = user_message.replace(local, eng)

    # ----------- EMERGENCY HELP DETECTION -----------
    emergency_words = ["help", "emergency", "sos", "ತುರ್ತು", "मदद", "आपात"]
    if any(word in user_message for word in emergency_words):
        response = {
            "en": "🚨 Emergency numbers:\n🚑 Ambulance: 108\n👮 Police: 100\n🔥 Fire: 101\n📞 National Emergency: 112",
            "hi": "🚨 आपातकालीन नंबर:\n🚑 एंबुलेंस: 108\n👮 पुलिस: 100\n🔥 फायर: 101\n📞 राष्ट्रीय आपातकाल: 112",
            "kn": "🚨 ತುರ್ತು ಸಂಖ್ಯೆ:\n🚑 ಆಂಬುಲೆನ್ಸ್: 108\n👮 ಪೊಲೀಸ್: 100\n🔥 ಅಗ್ನಿಶಾಮಕ: 101\n📞 ರಾಷ್ಟ್ರೀಯ ತುರ್ತು ಸಂಖ್ಯೆ: 112",
        }
        return jsonify({"message": response[lang], "showEmergency": True})

    # ---------------- WEATHER (fixed city extraction) ----------------
    if any(k in user_message for k in weather_keywords):
        words = user_message.split()

        # Base stopwords
        lang_stopwords = ["in"] + weather_keywords

        if lang == "hi":
            lang_stopwords += stopwords_hi
        elif lang == "kn":
            lang_stopwords += stopwords_kn

        # candidate words that are not stopwords
        candidates = [w for w in words if w not in lang_stopwords]

        city = candidates[-1] if candidates else ""

        if not city:
            return jsonify({"message": "⚠ शहर नहीं मिला / City not found"})

        # Map to API city
        city_api = city
        if lang == "kn" and city in city_aliases_kn:
            city_api = city_aliases_kn[city]
        elif lang == "hi" and city in city_aliases_hi:
            city_api = city_aliases_hi[city]

        # Also map via English alias (belagavi → Belgaum etc.)
        city_api = city_aliases_en.get(city_api, city_api)

        url = f"http://api.openweathermap.org/data/2.5/weather?q={city_api}&appid={WEATHER_API_KEY}&units=metric"
        data = requests.get(url).json()

        if data.get("cod") != 200:
            return jsonify({"message": "⚠ शहर नहीं मिला / City not found"})

        temp = data["main"]["temp"]
        desc = data["weather"][0]["description"]

        weather_responses = {
            "en": f"Weather in {city}: {temp}°C, {desc}",
            "hi": f"{city} का मौसम: {temp}°C, {desc}",
            "kn": f"{city} ಹವಾಮಾನ: {temp}°C, {desc}",
        }
        return jsonify({"message": weather_responses[lang]})

    # ---------------- RELIEF CENTER ----------------
    if "relief" in user_message or "shelter" in user_message:
        for city, centers in relief_centers.items():
            if city in user_message:
                names = ", ".join([c["name"] for c in centers])
                return jsonify({
                    "message": f"Relief centers in {city.title()}: {names}",
                    "relief_centers": centers
                })

        return jsonify({"message": "No relief center found", "relief_centers": []})

    # ---------------- DEFAULT ECHO ----------------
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

    return jsonify({"message": f"Nearest: {nearest['name']} ({round(min_dist,2)} km)", "relief_centers": [nearest]})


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
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
