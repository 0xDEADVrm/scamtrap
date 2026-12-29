"""Simulated suspects. Everything here is invented: phone numbers start with 5
(not valid for Indian mobiles), links use the reserved .example domain and the
bank codes and UPI handle do not exist."""

SCENARIOS = [
    {"id": "digital_arrest", "title": "Digital arrest threat", "language": "Tanglish",
     "intake": "Number reported by a citizen at the cyber crime desk", "script": [
        "Vanakkam, naan Mumbai Cyber Crime branch-la irundhu Inspector Arvind pesuren. Unga Aadhaar vachu anuppina parcel-la illegal drugs pidichirukkom.",
        "Unga mela case file aagiruchu. Neenga ippo digital arrest-la irukeenga. Yaar kittayum solla koodathu, video call cut panna koodathu.",
        "En direct number 55501 23456. Idhu serious matter, udane cooperate pannunga, illana arrest warrant varum.",
        "Verification-ku Rs 48,000 refundable deposit kattanum. UPI ID: skt.traders@demoupi",
        "UPI work aagalaya? Appo bank transfer pannunga. Account number 500100234567, IFSC DEMO0001234.",
        "Warrant copy inga irukku: https://cbi-verify.example/warrant/7781 . 30 minutes time thaan irukku.",
     ]},
    {"id": "investment", "title": "Stock tips group", "language": "English",
     "intake": "Message received on a police decoy number", "script": [
        "Hello! I am Riya from Alpha Wealth. Our trading group members get guaranteed returns of 40% monthly.",
        "You can call me on +91 55502 77889. Only 3 seats left in the VIP group today.",
        "Start small. Invest Rs 5,000 now and see the profit in 2 hours.",
        "Pay to our fund manager on UPI: skt.traders@demoupi and send me the screenshot.",
        "If UPI fails use account 700200998811, IFSC DEMO0005678.",
        "Register at www.alpha-wealth.example/join to see your profit live.",
     ]},
    {"id": "kyc", "title": "Bank KYC block", "language": "Tamil",
     "intake": "Number reported through the helpline", "script": [
        "வணக்கம், நான் வங்கி மேலாளர் பேசுகிறேன். உங்கள் கணக்கு இன்று முடக்கப்படும், KYC புதுப்பிக்கவில்லை.",
        "உடனே இந்த எண்ணை அழைக்கவும்: 5550123456. யாரிடமும் சொல்லாதீர்கள்.",
        "KYC கட்டணம் ₹2,500 செலுத்த வேண்டும். kyc.help@demoupi",
        "இந்த இணைப்பில் பதிவு செய்யுங்கள் https://kyc-update.example/ta பிறகு வரும் OTP சொல்லுங்கள்.",
     ]},
    {"id": "wrong_number", "title": "Harmless wrong number", "language": "English",
     "intake": "Number reported by a citizen by mistake", "script": [
        "Hi Priya, are we still meeting for the temple visit on Sunday?",
        "It's me, Kavitha from the music class.",
        "Oh sorry, I think I saved the wrong contact. Apologies for the trouble!",
     ]},
]
