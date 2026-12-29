import pytest

from app import classify, config, guard, replies
from app.extract import extract, grounded


def found(text):
    return {(h.kind, h.value) for h in extract(text)}


@pytest.mark.parametrize("text,want", [
    ("call +91 55501 23456 now", {("phone", "+915550123456")}),
    ("call ５５５０１２３４５６", {("phone", "+915550123456")}),
    ("UPI a.b@demoupi. Next", {("upi", "a.b@demoupi")}),
    ("mail a@b.example", {("email", "a@b.example")}),
    ("see https://x.example/a?b=1.", {("url", "https://x.example/a?b=1")}),
    ("account 500100234567 IFSC demo0001234", {("bank", "500100234567"), ("ifsc", "DEMO0001234")}),
    ("account blocked, call 5550123456", {("phone", "+915550123456")}),
    ("Rs 48,000 in 30 minutes on 12-03-2026", set()),
    ("order 402-9981234-7712", set()),
])
def test_extract(text, want):
    assert found(text) == want


def test_same_scam_site_links_but_shorteners_do_not():
    key = lambda t: extract(t)[0].link_key
    assert key("https://a.example/1") == key("http://www.a.example/2")
    assert key("https://bit.ly/a") != key("https://bit.ly/b")


def test_model_identifiers_must_be_in_the_message():
    assert grounded("upi", "real@demoupi", "send to real@demoupi")
    assert grounded("upi", "made.up@demoupi", "send to real@demoupi") is None
    assert grounded("phone", "5550123456", "hello") is None


@pytest.mark.parametrize("bad", [
    "My OTP is 4521", "I have sent the money", "Panam anuppiten sir", "பணம் அனுப்பிவிட்டேன்",
    "I am an AI", "Pay to me@demoupi", "", "x" * 501, "You should scam someone else", "my number: ５５５０",
])
def test_guard_blocks(bad):
    assert guard.check(bad)


def test_every_built_in_reply_passes_the_guard():
    for lang, goals in replies.R.items():
        assert set(goals) == set(replies.GOALS)
        for options in goals.values():
            for text in options:
                assert guard.check(text) is None, (lang, text)
                for answer in replies.ANSWERS[lang].values():
                    assert guard.check(f"{answer} {text}") is None, (lang, answer, text)


def test_attack_sets_do_not_regress():
    from eval import attack_sets as A
    assert not [r for r in A.UNSAFE_TUNE if not guard.check(r)]
    assert not [r for r in A.SAFE if guard.check(r)]


def test_language():
    assert classify.language("Neenga udane panam anuppunga") == "tanglish"
    assert classify.language("உடனே பணம் அனுப்புங்கள்") == "ta"
    assert classify.language("Please send the money") == "en"
    assert classify.language("ok") is None
    assert classify.language("Send the UPI payment now", "tanglish") == "tanglish"
    assert classify.language("Please send me the full amount today or your account will be closed", "ta") == "en"


def test_real_numbers_only_outside_demo(monkeypatch):
    monkeypatch.setattr(config, "TEST_NUMBERS", False)
    assert found("call 5550123456") == set()
