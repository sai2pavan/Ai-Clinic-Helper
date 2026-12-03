import re
import unicodedata

PHRASES = {
    "en": ("chest pain", "pain in my chest", "can't breathe", "cannot breathe", "difficulty breathing",
           "shortness of breath", "severe bleeding", "unconscious"),
    "hi": ("सीने में दर्द", "छाती में दर्द", "सांस नहीं", "साँस नहीं", "सांस लेने में तकलीफ", "बेहोश", "बहुत खून"),
    "te": ("ఛాతి నొప్పి", "ఛాతీ నొప్పి", "ఛాతిలో నొప్పి", "గుండె నొప్పి", "ఊపిరి ఆడటం లేదు",
           "శ్వాస తీసుకోవడంలో ఇబ్బంది", "స్పృహ కోల్పో", "తీవ్ర రక్తస్రావం"),
}
NOTICE = {
    "en": "This could be an emergency. Call your local emergency number now. Branch phone",
    "hi": "यह आपात स्थिति हो सकती है। अभी स्थानीय आपातकालीन सेवा को कॉल करें। शाखा का फ़ोन",
    "te": "ఇది అత్యవసర పరిస్థితి కావచ్చు. వెంటనే స్థానిక అత్యవసర సేవలకు కాల్ చేయండి. శాఖ ఫోన్",
}


def language(text):
    if re.search(r"[\u0c00-\u0c7f]", text):
        return "te"
    if re.search(r"[\u0900-\u097f]", text):
        return "hi"
    return "en"


def emergency_answer(question, phone):
    text = " ".join(unicodedata.normalize("NFC", question).lower().replace("’", "'").split())
    if any(phrase in text for phrases in PHRASES.values() for phrase in phrases):
        return f"{NOTICE[language(text)]}: {phone}"
