"""Curated major-city options for supported search markets.

The list focuses on commonly searched commercial cities, not every municipality.
Users can still enter an unlisted city using the manual option in the dashboard.
"""

COUNTRY_CITIES = {
    "Pakistan": [
        "Ahmedpur East", "Arifwala", "Attock", "Bahawalnagar", "Bahawalpur", "Bannu",
        "Batkhela", "Bhakkar", "Burewala", "Chakwal", "Charsadda", "Chiniot",
        "Chishtian", "Daska", "Dera Ghazi Khan", "Dera Ismail Khan", "Faisalabad",
        "Ghotki", "Gilgit", "Gojra", "Gujranwala", "Gujrat", "Gwadar", "Hafizabad",
        "Hyderabad", "Islamabad", "Jacobabad", "Jaranwala", "Jhang", "Jhelum",
        "Kamoke", "Karachi", "Kasur", "Khanewal", "Kharian", "Khushab", "Kohat",
        "Kot Addu", "Lahore", "Larkana", "Mandi Bahauddin", "Mardan", "Mingora",
        "Mirpur", "Multan", "Muridke", "Muzaffarabad", "Nawabshah", "Okara",
        "Pakpattan", "Peshawar", "Quetta", "Rahim Yar Khan", "Rawalpindi",
        "Sadiqabad", "Sahiwal", "Sargodha", "Sheikhupura", "Shikarpur", "Sialkot",
        "Sukkur", "Swabi", "Tando Adam", "Taxila", "Turbat", "Vehari", "Wah Cantonment",
    ],
    "United Kingdom": [
        "Aberdeen", "Bath", "Belfast", "Birmingham", "Blackpool", "Bolton", "Bournemouth",
        "Bradford", "Brighton", "Bristol", "Cambridge", "Canterbury", "Cardiff",
        "Coventry", "Derby", "Dundee", "Edinburgh", "Exeter", "Glasgow", "Gloucester",
        "Hull", "Leeds", "Leicester", "Liverpool", "London", "Luton", "Manchester",
        "Milton Keynes", "Newcastle upon Tyne", "Norwich", "Nottingham", "Oxford",
        "Peterborough", "Plymouth", "Portsmouth", "Preston", "Reading", "Sheffield",
        "Southampton", "Stoke-on-Trent", "Sunderland", "Swansea", "Swindon", "Wolverhampton", "York",
    ],
    "United States": [
        "Atlanta", "Austin", "Baltimore", "Boston", "Charlotte", "Chicago", "Cincinnati",
        "Cleveland", "Columbus", "Dallas", "Denver", "Detroit", "El Paso", "Fort Worth",
        "Houston", "Indianapolis", "Jacksonville", "Kansas City", "Las Vegas", "Los Angeles",
        "Louisville", "Memphis", "Miami", "Milwaukee", "Minneapolis", "Nashville",
        "New Orleans", "New York City", "Oakland", "Oklahoma City", "Orlando", "Philadelphia",
        "Phoenix", "Pittsburgh", "Portland", "Raleigh", "Sacramento", "San Antonio",
        "San Diego", "San Francisco", "San Jose", "Seattle", "Tampa", "Tucson", "Washington, D.C.",
    ],
    "India": [
        "Agra", "Ahmedabad", "Amritsar", "Aurangabad", "Bengaluru", "Bhopal", "Bhubaneswar",
        "Chandigarh", "Chennai", "Coimbatore", "Dehradun", "Delhi", "Faridabad", "Ghaziabad",
        "Gurugram", "Guwahati", "Hyderabad", "Indore", "Jaipur", "Jalandhar", "Jammu",
        "Jodhpur", "Kanpur", "Kochi", "Kolkata", "Kozhikode", "Lucknow", "Ludhiana",
        "Madurai", "Mangaluru", "Meerut", "Mumbai", "Mysuru", "Nagpur", "Nashik",
        "Noida", "Patna", "Prayagraj", "Pune", "Raipur", "Rajkot", "Ranchi", "Surat",
        "Thane", "Thiruvananthapuram", "Vadodara", "Varanasi", "Vijayawada", "Visakhapatnam",
    ],
    "United Arab Emirates": [
        "Abu Dhabi", "Ajman", "Al Ain", "Dibba Al-Fujairah", "Dubai", "Fujairah",
        "Jebel Ali", "Khor Fakkan", "Madinat Zayed", "Ras Al Khaimah", "Ruwais",
        "Sharjah", "Umm Al Quwain",
    ],
    "Canada": [
        "Barrie", "Brampton", "Burnaby", "Calgary", "Edmonton", "Gatineau", "Halifax",
        "Hamilton", "Kelowna", "Kingston", "Kitchener", "London", "Markham", "Mississauga",
        "Moncton", "Montreal", "Niagara Falls", "Oakville", "Ottawa", "Quebec City",
        "Regina", "Richmond", "Saskatoon", "Surrey", "Toronto", "Vancouver", "Victoria",
        "Waterloo", "Windsor", "Winnipeg",
    ],
    "Australia": [
        "Adelaide", "Albury", "Ballarat", "Bendigo", "Brisbane", "Canberra", "Cairns",
        "Darwin", "Geelong", "Gold Coast", "Hobart", "Launceston", "Mackay", "Melbourne",
        "Newcastle", "Perth", "Sunshine Coast", "Sydney", "Toowoomba", "Townsville", "Wollongong",
    ],
    "Saudi Arabia": [
        "Abha", "Al Bahah", "Al Hofuf", "Al Khobar", "Arar", "Buraidah", "Dammam",
        "Dhahran", "Hail", "Jazan", "Jeddah", "Jubail", "Khamis Mushait", "Madinah",
        "Mecca", "Najran", "Qatif", "Riyadh", "Tabuk", "Taif", "Yanbu",
    ],
    "Germany": [
        "Aachen", "Augsburg", "Berlin", "Bielefeld", "Bochum", "Bonn", "Bremen",
        "Darmstadt", "Dortmund", "Dresden", "Duisburg", "Düsseldorf", "Essen",
        "Frankfurt", "Freiburg", "Gelsenkirchen", "Hamburg", "Hannover", "Heidelberg",
        "Karlsruhe", "Kiel", "Köln", "Leipzig", "Mainz", "Mannheim", "München",
        "Münster", "Nürnberg", "Stuttgart", "Wiesbaden", "Wuppertal",
    ],
    "France": [
        "Aix-en-Provence", "Amiens", "Angers", "Bordeaux", "Brest", "Caen", "Clermont-Ferrand",
        "Dijon", "Grenoble", "Le Havre", "Le Mans", "Lille", "Limoges", "Lyon",
        "Marseille", "Metz", "Montpellier", "Nancy", "Nantes", "Nice", "Nîmes",
        "Orléans", "Paris", "Perpignan", "Reims", "Rennes", "Rouen", "Saint-Étienne",
        "Strasbourg", "Toulon", "Toulouse", "Tours", "Versailles",
    ],
    "Singapore": ["Singapore"],
}

WORLDWIDE_CITIES = sorted({city for cities in COUNTRY_CITIES.values() for city in cities})


def cities_for_country(country: str) -> list[str]:
    if country == "Worldwide":
        return WORLDWIDE_CITIES
    return COUNTRY_CITIES.get(country, [])
