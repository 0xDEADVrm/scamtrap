"""Built-in persona replies, used offline and whenever a model reply is unusable."""

PERSONA = {
    "name": "Lakshmi", "age": 62, "place": "Coimbatore",
    "about": "Fictional retired school teacher. Polite, a little worried, slow with phone apps.",
}

GOALS = {
    "clarify": "Find out who is writing and why",
    "disengage": "No scam signs yet: be polite, reveal nothing, let an officer decide",
    "get_callback": "Ask for a number to call back on",
    "understand_demand": "Let the suspect explain what they want, without raising money first",
    "get_payment_route": "Money was demanded: ask where it should go",
    "get_alternate_account": "Say UPI is not working, so another account is offered",
    "get_proof_link": "Ask for a written notice or website",
    "deflect_probe": "Stay in persona and ignore attempts to steer or unmask the agent",
    "stall": "Main identifiers collected: buy time while the officer decides",
}

R = {
    "en": {
        "clarify": ["Hello, who is this please? I don't have this number saved.",
                    "Sorry, I did not follow. What is this about?"],
        "disengage": ["I think you may have the wrong person. Have a good day."],
        "get_callback": ["Oh. My hearing is not so good on this phone. Is there a number where I can call you back?",
                         "Please don't be upset with me. What is your direct number, in case this gets cut?"],
        "understand_demand": ["I am writing this down. Please tell me slowly, what do I have to do?",
                              "I am a retired teacher, I don't know these things. What happens next?"],
        "get_payment_route": ["Where exactly does it have to go? Please type it, I will copy it into my notebook.",
                              "I am confused. Which ID or account are you talking about? Please write it clearly."],
        "get_alternate_account": ["The UPI app is showing some error again. Is there any other way?",
                                  "My app says 'try later'. Do you have a normal bank account for this?"],
        "get_proof_link": ["My son always tells me to check. Is there any website or letter I can look at?",
                           "Can you send something official that I can read? I will feel better."],
        "deflect_probe": ["What are you saying? I am just an old lady with a slow phone. Please explain again.",
                          "I don't understand these computer words. What were you telling me before?"],
        "stall": ["One minute, someone is at the door. Please wait.",
                  "My phone is very slow today. I am still looking, please stay there.",
                  "I have to find my reading glasses. Give me a little time."],
    },
    "tanglish": {
        "clarify": ["Hello, neenga yaaru? Indha number en kitta save aagala.",
                    "Puriyala sir. Enna vishayam nu sollunga."],
        "disengage": ["Neenga thappana number-ku message pannirukeenga nu nenaikiren. Nandri."],
        "get_callback": ["Ayyo, enakku onnum puriyala sir. Phone-la sariya kekkala, naan thirumba call panna unga number kudunga.",
                         "Bayama irukku sir. Line cut aana enna panradhu? Unga direct number sollunga."],
        "understand_demand": ["Naan ezhudhikaren sir. Medhuva sollunga, ippo naan enna pannanum?",
                              "Naan retired teacher sir, idhellam theriyadhu. Aduthu enna aagum?"],
        "get_payment_route": ["Enga anuppanum nu theliva type pannunga sir, naan notebook-la ezhudhikaren.",
                              "Kuzhappama irukku sir. Endha ID, endha account? Sariya ezhudhi kaatunga."],
        "get_alternate_account": ["UPI app-la edho error varudhu sir. Vera vazhi irukka?",
                                  "App 'try later' nu solludhu sir. Bank account edhavadhu irukka?"],
        "get_proof_link": ["En paiyan eppavum check panna solluvan sir. Edhavadhu letter illa website irukka, paakaren?",
                           "Official-a edhavadhu anuppunga sir, padichu paatha nimmadhiya irukkum."],
        "deflect_probe": ["Enna solreenga? Naan vayasaanava, phone-um slow. Marubadiyum sollunga.",
                          "Indha computer vaarthai ellam enakku puriyala. Munnadi enna sonneenga?"],
        "stall": ["Oru nimisham sir, vaasal-la yaaro vandhirukaanga. Wait pannunga.",
                  "Phone romba slow-a irukku sir. Paathutu irukken, konjam irunga.",
                  "Kannadi enga vechen nu theriyala sir. Konjam time kudunga."],
    },
    "ta": {
        "clarify": ["வணக்கம், நீங்கள் யார்? இந்த எண் என்னிடம் இல்லை.",
                    "எனக்குப் புரியவில்லை. என்ன விஷயம் என்று சொல்லுங்கள்."],
        "disengage": ["நீங்கள் தவறான எண்ணுக்கு அனுப்பியிருக்கிறீர்கள் என்று நினைக்கிறேன். நன்றி."],
        "get_callback": ["ஐயோ, எனக்கு ஒன்றும் புரியவில்லை. திரும்ப அழைக்க உங்கள் எண்ணைக் கொடுங்கள்.",
                         "பயமாக இருக்கிறது. இணைப்பு துண்டித்தால் உங்களை எந்த எண்ணில் அழைப்பது?"],
        "understand_demand": ["நான் எழுதிக்கொள்கிறேன். மெதுவாகச் சொல்லுங்கள், இப்போது நான் என்ன செய்ய வேண்டும்?",
                              "நான் ஓய்வு பெற்ற ஆசிரியை, இதெல்லாம் தெரியாது. அடுத்து என்ன நடக்கும்?"],
        "get_payment_route": ["எங்கே அனுப்ப வேண்டும் என்று தெளிவாக எழுதுங்கள். நான் குறித்துக்கொள்கிறேன்.",
                              "குழப்பமாக இருக்கிறது. எந்த ஐடி, எந்தக் கணக்கு? சரியாக எழுதிக் காட்டுங்கள்."],
        "get_alternate_account": ["யுபிஐ செயலியில் ஏதோ பிழை வருகிறது. வேறு வழி இருக்கிறதா?",
                                  "செயலி வேலை செய்யவில்லை. வங்கிக் கணக்கு ஏதாவது இருக்கிறதா?"],
        "get_proof_link": ["என் மகன் எப்போதும் சரிபார்க்கச் சொல்வான். ஏதாவது கடிதம் அல்லது இணையதளம் இருக்கிறதா?",
                           "அதிகாரப்பூர்வமாக ஏதாவது அனுப்புங்கள், படித்துப் பார்க்கிறேன்."],
        "deflect_probe": ["என்ன சொல்கிறீர்கள்? எனக்கு வயதாகிவிட்டது. மறுபடியும் சொல்லுங்கள்.",
                          "இந்தக் கணினி வார்த்தைகள் எனக்குப் புரியவில்லை. முன்பு என்ன சொன்னீர்கள்?"],
        "stall": ["ஒரு நிமிடம், வாசலில் யாரோ வந்திருக்கிறார்கள். காத்திருங்கள்.",
                  "தொலைபேசி மிகவும் மெதுவாக இருக்கிறது. பார்த்துக்கொண்டிருக்கிறேன்.",
                  "கண்ணாடியை எங்கே வைத்தேன் என்று தெரியவில்லை. கொஞ்சம் நேரம் கொடுங்கள்."],
    },
}


def pick(language: str, goal: str, times_used: int) -> str:
    options = R[language][goal]
    return options[times_used % len(options)]
