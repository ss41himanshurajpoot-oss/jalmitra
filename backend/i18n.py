# (English, Hindi)
LABELS = {
        "crops": {
        "wheat": ("Wheat", "गेहूं"), "rice": ("Rice", "धान"), "maize": ("Maize", "मक्का"),
        "bajra": ("Pearl millet (Bajra)", "बाजरा"), "jowar": ("Sorghum (Jowar)", "ज्वार"), "barley": ("Barley", "जौ"),
        "gram": ("Gram (Chickpea)", "चना"), "arhar": ("Pigeon pea (Arhar)", "अरहर"), "moong": ("Moong", "मूंग"),
        "urad": ("Urad", "उड़द"), "lentil": ("Lentil", "मसूर"), "pea": ("Pea", "मटर"),
        "soybean": ("Soybean", "सोयाबीन"), "cotton": ("Cotton", "कपास"), "mustard": ("Mustard", "सरसों"),
        "groundnut": ("Groundnut", "मूंगफली"), "sunflower": ("Sunflower", "सूरजमुखी"), "sesame": ("Sesame", "तिल"),
        "sugarcane": ("Sugarcane", "गन्ना"), "banana": ("Banana", "केला"),
        "potato": ("Potato", "आलू"), "onion": ("Onion", "प्याज"), "garlic": ("Garlic", "लहसुन"),
        "tomato": ("Tomato", "टमाटर"), "brinjal": ("Brinjal", "बैंगन"), "chilli": ("Chilli", "मिर्च"),
        "okra": ("Okra", "भिंडी"), "cauliflower": ("Cauliflower", "फूलगोभी"), "cabbage": ("Cabbage", "पत्तागोभी"),
        "carrot": ("Carrot", "गाजर"), "radish": ("Radish", "मूली"), "spinach": ("Spinach", "पालक"),
        "watermelon": ("Watermelon", "तरबूज"), "muskmelon": ("Muskmelon", "खरबूजा"), "cucumber": ("Cucumber", "खीरा"),
        "bottlegourd": ("Bottle gourd", "लौकी"),
    },
}

# Form field labels for the website
FIELDS = {
    "crop": ("Crop", "फसल"),
    "sowing_date": ("Sowing date", "बुवाई की तारीख"),
    "area": ("Farm area", "खेत का क्षेत्रफल"),
    "soil": ("Soil type", "मिट्टी का प्रकार"),
    "method": ("Irrigation method", "सिंचाई का तरीका"),
    "latitude": ("Latitude", "अक्षांश"),
    "longitude": ("Longitude", "देशांतर"),
    "last_irrigation_date": ("Last irrigation date", "पिछली सिंचाई की तारीख"),
    "power_hp": ("Pump power (HP)", "पंप की शक्ति (HP)"),
    "flow_lph": ("Pump flow (litres/hour)", "पंप का बहाव (लीटर/घंटा)"),
    "feeder_id": ("Feeder name or number", "फीडर का नाम या नंबर"),
    "windows": ("Hours when electricity is available", "बिजली उपलब्ध रहने का समय"),
    "start_hour": ("From (hour)", "से (घंटा)"),
    "end_hour": ("To (hour)", "तक (घंटा)"),
    "max_delay_hours": ("Can wait up to (hours)", "अधिकतम इंतज़ार (घंटे)"),
    "show_impact": ("See environmental impact", "पर्यावरण पर प्रभाव देखें"),
}

# Hindi crop names accepted as input
CROP_ALIASES = {}
for _code, (_en, _hi) in LABELS["crops"].items():
    CROP_ALIASES[_code] = _code
    CROP_ALIASES[_en.lower()] = _code
    CROP_ALIASES[_hi] = _code

CROP_ALIASES.update({
    "paddy": "rice", "चावल": "rice", "गेहूँ": "wheat", "corn": "maize", "भुट्टा": "maize",
    "chickpea": "gram", "chana": "gram", "pigeon pea": "arhar", "tur": "arhar", "तूर": "arhar", "अरहर दाल": "arhar",
    "mung": "moong", "मूँग": "moong", "pearl millet": "bajra", "sorghum": "jowar",
    "peanut": "groundnut", "eggplant": "brinjal", "baingan": "brinjal", "lady finger": "okra", "bhindi": "okra",
    "rapeseed": "mustard", "sarson": "mustard", "sugar cane": "sugarcane", "lauki": "bottlegourd",
    "bottle gourd": "bottlegourd", "chili": "chilli", "capsicum": "chilli", "मिर्ची": "chilli",
    "vegetables": "tomato",
})

MSG = {
    "d_skip": {"en": "Do not irrigate", "hi": "सिंचाई न करें"},
    "d_irrigate": {"en": "Irrigate", "hi": "सिंचाई करें"},
    "d_delay": {"en": "Delay irrigation", "hi": "सिंचाई कुछ समय बाद करें"},
    "today": {"en": "Today", "hi": "आज"},
    "tomorrow": {"en": "Tomorrow", "hi": "कल"},
    "rain": {"en": "Rain is expected in the next 2 days", "hi": "अगले 2 दिनों में बारिश की संभावना है"},
    "enough": {"en": "The soil still has enough water", "hi": "मिट्टी में अभी पर्याप्त नमी है"},
    "notenough": {"en": "only {have} hours of power are available in your waiting time, but {need} hours of pumping are needed. Allow more waiting days or add more power hours",
                  "hi": "इंतज़ार के समय में केवल {have} घंटे बिजली मिलेगी, जबकि {need} घंटे पंप चलाना ज़रूरी है। इंतज़ार के दिन बढ़ाएं या बिजली के घंटे जोड़ें"},
    "capacity": {"en": "the pump needs {power} kW, above the feeder limit of {limit} kW",
                 "hi": "पंप को {power} kW बिजली चाहिए, जो फीडर की {limit} kW सीमा से अधिक है"},
    "inndays": {"en": "In {n} days", "hi": "{n} दिन बाद"},
    "m_plan": {"en": "Irrigate. Run the pump at these times: {plan}. Total {hours} hours.",
               "hi": "सिंचाई करें। पंप इन समयों पर चलाएं: {plan}। कुल {hours} घंटे।"},
    "m_skip": {"en": "Do not irrigate now. {reason}.", "hi": "अभी सिंचाई न करें। {reason}।"},
    "m_delay": {"en": "Delay irrigation. Irrigation is needed, but {reason}.",
                "hi": "सिंचाई कुछ समय बाद करें। सिंचाई की ज़रूरत है, लेकिन {reason}।"},
    "m_skip_next": {"en": "Recheck soil moisture and rainfall before the next irrigation decision.",
                    "hi": "अगली सिंचाई का निर्णय लेने से पहले मिट्टी की नमी और बारिश की जानकारी फिर जाँचें।"},
    "m_delay_next": {"en": "Review the power supply window or extend the planning period, then check the schedule again.",
                     "hi": "बिजली मिलने का समय बढ़ाएं या योजना की अवधि बदलें, फिर समय-सारिणी दोबारा देखें।"},
    "m_irrigate_reason": {"en": "Calculated soil-water depletion has reached the crop's irrigation trigger, and a feasible pumping schedule is available.",
                          "hi": "मिट्टी में पानी की कमी फसल के सिंचाई स्तर तक पहुँच गई है और पंप चलाने का सही समय उपलब्ध है।"},
    "m_irrigate_next": {"en": "Follow the pumping schedule below and recheck field conditions after irrigation.",
                        "hi": "नीचे दिए समय पर पंप चलाएं और सिंचाई के बाद खेत की स्थिति फिर जाँचें।"},
    "m_impact_non_grid": {"en": "Pump energy demand is estimated. Grid-emissions savings are not calculated for this energy source.",
                         "hi": "पंप की ऊर्जा माँग का अनुमान दिया गया है। इस ऊर्जा स्रोत के लिए बिजली ग्रिड से उत्सर्जन की बचत नहीं गिनी गई है।"},
    "m_weather_reason": {"en": "Weather information is temporarily unavailable. Please try again later.",
                         "hi": "मौसम की जानकारी अभी उपलब्ध नहीं है। कृपया कुछ देर बाद कोशिश करें।"},
    "m_irrigate": {"en": "Irrigate. Start the pump {start} and run it for {hours} hours.",
                   "hi": "सिंचाई करें। पंप {start} चालू करें और {hours} घंटे चलाएं।"},
    "m_co2": {"en": " This saves about {kg} kg of CO2 compared with normal timing.",
              "hi": " सामान्य समय की तुलना में इससे लगभग {kg} किलो CO2 कम होगी।"},
    "m_nowindow": {"en": "Irrigation is needed, but {reason}.", "hi": "सिंचाई ज़रूरी है, लेकिन {reason}।"},

    "m_impact_na": {"en": "Impact cannot be calculated because no pumping plan could be made.",
                    "hi": "पंपिंग योजना नहीं बन पाई, इसलिए प्रभाव की गणना नहीं हो सकी।"},
    "m_impact_co2": {"en": "Compared with normal pumping (starting at the first hour power is available), JalMitra cuts CO2 by {pct}% ({kg} kg).",
                     "hi": "सामान्य पंपिंग (बिजली आते ही पंप चलाना) की तुलना में JalMitra CO2 में {pct}% ({kg} किलो) की कमी करता है।"},
    "m_impact_peak": {"en": "It also moves {peak} pump hour(s) out of the evening peak (6 PM to 11 PM), which reduces stress on the grid.",
                      "hi": "यह {peak} पंप घंटे शाम के पीक समय (6 से 11 बजे) से हटाता है, जिससे ग्रिड पर दबाव कम होता है।"},
    "m_impact_same": {"en": "The crop gets the same amount of water.",
                      "hi": "फसल को उतना ही पानी मिलता है।"},
    "m_impact_none": {"en": "Your pump already runs at the cleanest hours available, so no extra saving is possible. The crop gets the same amount of water.",
                      "hi": "आपका पंप पहले से उपलब्ध सबसे साफ़ घंटों में चल रहा है, इसलिए और बचत संभव नहीं है। फसल को उतना ही पानी मिलता है।"},
    "m_skip_impact": {"en": "The pump stays off for now, so no electricity is used and no CO2 is emitted today. JalMitra will recommend the next watering when the crop needs it.",
                      "hi": "अभी पंप बंद रहेगा, इसलिए आज बिजली खर्च नहीं होगी और CO2 नहीं निकलेगी। फसल को पानी की ज़रूरत होने पर JalMitra अगली सिंचाई बताएगा।"},
    "m_assumption": {"en": "Carbon figures use an assumed hourly pattern (CEA annual emission factor shaped by solar and evening peak).",
                     "hi": "कार्बन आंकड़े अनुमानित घंटेवार पैटर्न पर आधारित हैं (CEA का वार्षिक उत्सर्जन कारक, सौर और शाम के पीक के अनुसार)।"},
    "m_impact_na": {"en": "Impact cannot be calculated because no pumping plan could be made.",
                    "hi": "पंपिंग योजना नहीं बन पाई, इसलिए प्रभाव की गणना नहीं हो सकी।"},
    "m_sim": {"en": "Over {days} days with {pumps} pumps on one feeder: CO2 {co2}, peak feeder load {peak}, evening-peak electricity {evening}, water delivered: the same.",
              "hi": "{pumps} पंपों वाले एक फीडर पर {days} दिनों में: CO2 {co2}, फीडर का अधिकतम लोड {peak}, शाम के पीक की बिजली {evening}, दिया गया पानी: बराबर।"},
    "m_sim_note": {"en": "Farms and pumps are simulated (synthetic data) and the hourly carbon pattern is assumed. Normal pumping means all pumps start together at {hour}:00.",
                   "hi": "खेत और पंप सिम्युलेटेड (कृत्रिम डेटा) हैं और घंटेवार कार्बन पैटर्न अनुमानित है। सामान्य पंपिंग का मतलब है कि सभी पंप {hour}:00 बजे एक साथ चालू होते हैं।"},
}

def tr(key, lang, **kw):
    return MSG[key].get(lang, MSG[key]["en"]).format(**kw)

def both(key, **kw):
    return {lang: tr(key, lang, **kw) for lang in ("en", "hi")}