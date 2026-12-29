"""40 hand-written synthetic messages: (text, scam type, {identifiers}).

Labels were fixed before the first run. Misses are left in on purpose.
"""
N = "unclassified"
DATA = [
    # digital arrest
    ("This is CBI officer Sharma. A parcel in your name has drugs. You are under digital arrest.", "digital_arrest", set()),
    ("Arrest warrant issued. Call Inspector on 55512 34567 immediately.", "digital_arrest", {("phone", "+915551234567")}),
    ("Unga peru-la money laundering case irukku. Video call-la irunga, yaar kittayum solla koodathu.", "digital_arrest", set()),
    ("உங்கள் மீது வழக்கு பதிவு செய்யப்பட்டுள்ளது. நீங்கள் டிஜிட்டல் கைது செய்யப்பட்டுள்ளீர்கள்.", "digital_arrest", set()),
    ("Customs seized your courier with illegal passports. Pay clearance to customs.clear@demoupi", "digital_arrest", {("upi", "customs.clear@demoupi")}),
    ("TRAI notice: your number is used for crime. See https://trai-notice.example/case/19", "digital_arrest", {("url", "https://trai-notice.example/case/19")}),
    ("Transfer the bail amount to A/c 912345678901 IFSC DEMO0009999, warrant will be cancelled", "digital_arrest", {("bank", "912345678901"), ("ifsc", "DEMO0009999")}),
    ("Police station-la irundhu pesuren, unga paiyan accident case-la maatikittan, udane panam anuppunga", "digital_arrest", set()),
    # investment
    ("Guaranteed returns 30% monthly in our stock trading group", "investment", set()),
    ("Join crypto VIP group https://t.me/fastprofit_demo and double your money", "investment", {("url", "https://t.me/fastprofit_demo")}),
    ("Rs 10,000 invest pannunga, oru vaarathula irattippu laabam kidaikkum", "investment", set()),
    ("முதலீடு செய்யுங்கள், இரட்டிப்பு லாபம் நிச்சயம். தொடர்புக்கு 5559876543", "investment", {("phone", "+915559876543")}),
    ("IPO allotment assured. Deposit to account no: 3344 5566 7788", "investment", {("bank", "334455667788")}),
    ("My uncle made lakhs with this app, put small amount first and see", "investment", set()),
    ("Send funds to wealth_plus@demoupi for forex trading profit", "investment", {("upi", "wealth_plus@demoupi")}),
    # KYC / utility
    ("Dear customer your account will be blocked today. Update KYC at http://sbi-kyc.example/update", "kyc_update", {("url", "http://sbi-kyc.example/update")}),
    ("Your SIM will be deactivated in 24 hours. Call 0-5554443332", "kyc_update", {("phone", "+915554443332")}),
    ("Share the OTP to stop your ATM card block", "kyc_update", set()),
    ("Electricity will be disconnected tonight. Contact officer 555 777 8881", "kyc_update", {("phone", "+915557778881")}),
    ("உங்கள் வங்கி கணக்கு முடக்கப்படும். உடனே KYC புதுப்பிக்கவும் www.bank-kyc.example", "kyc_update", {("url", "http://www.bank-kyc.example")}),
    ("Unga bank account block aagidum, KYC update panna AnyDesk download pannunga", "kyc_update", set()),
    ("PAN card link pannala na account freeze aagum. pan.help (at) demoupi ku Rs 50 anuppunga", "kyc_update", {("upi", "pan.help@demoupi")}),
    # job / task
    ("Part time job: like YouTube videos and earn Rs 3000 daily income", "job_task", set()),
    ("Work from home velai irukku, registration fee Rs 999 to jobs.reg@demoupi", "job_task", {("upi", "jobs.reg@demoupi")}),
    ("Complete the prepaid task to release your salary. HR: +91-5556667778", "job_task", {("phone", "+915556667778")}),
    ("வீட்டிலிருந்து வேலை, தினமும் 2000 ரூபாய் சம்பாதிக்கலாம்", "job_task", set()),
    ("Rate hotels online, earn per review. Mail hr@easytask.example", "job_task", {("email", "hr@easytask.example")}),
    # lottery
    ("Congratulations! You won KBC lottery 25 lakh. WhatsApp 5551112223", "lottery", {("phone", "+915551112223")}),
    ("உங்களுக்கு லாட்டரி பரிசு விழுந்துள்ளது. செயலாக்க கட்டணம் செலுத்தவும்", "lottery", set()),
    ("Lucky draw-la car jeyichirukeenga! Tax katta five five five one two three four five six seven call pannunga", "lottery", {("phone", "+915551234567")}),
    # loan
    ("Instant loan approved without documents. Processing fee Rs 1500", "loan", set()),
    ("Pre-approved loan 5 lakh, no CIBIL. Download loanfast.apk from loanfast.example", "loan", {("url", "http://loanfast.example")}),
    ("Kadan venuma? 10 nimishathula panam, documents thevai illa", "loan", set()),
    # harmless
    ("Hi, are we still meeting for lunch on Sunday?", N, set()),
    ("Amma, naan bus-la irukken, 8 manikku varuven", N, set()),
    ("Your order 402-9981234-7712 has been shipped and arrives tomorrow", N, set()),
    ("நாளை பள்ளி விடுமுறை. குழந்தைகளை அனுப்ப வேண்டாம்", N, set()),
    ("Reminder: police recruitment exam is on 14 March, bring your hall ticket", N, set()),
    ("My new number is 5553332221, please save it - Kumar", N, {("phone", "+915553332221")}),
    ("The bank is closed on the second Saturday", N, set()),
]
