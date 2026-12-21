from app.profile.contacts import candidate_emails, role_rank
from app.profile.extract import deterministic
from app.quality.clean import canonical_domain, clean_name, clean_phone, dedupe, validate


def test_canonical_domain():
    assert canonical_domain("https://www.Acme.com.au/path?x=1") == "acme.com.au"
    assert canonical_domain("acme.com.au") == "acme.com.au"


def test_phone_and_name_cleaning():
    assert clean_phone("(02) 5550 1842", "AU") == "+61 2 5550 1842"
    assert clean_phone("not a phone") == ""
    assert clean_name("john   smith") == "John Smith"
    assert clean_name("McDonald Dental") == "McDonald Dental"


def test_dedupe_on_domain_and_fuzzy_name_phone():
    rows = [{"domain": "a.com", "name": "Acme Dental", "phone": "1"},
            {"domain": "a.com", "name": "Acme Dental Pty", "phone": "1"},
            {"domain": "b.com", "name": "Acme Dental", "phone": "1"},
            {"domain": "c.com", "name": "Other", "phone": "2"}]
    kept, removed = dedupe(rows)
    assert removed == 2 and [k["domain"] for k in kept] == ["a.com", "c.com"]


def test_validate():
    assert validate({"domain": "", "name": "X"}) == "no usable website"
    assert validate({"domain": "x.com", "name": ""}) == "no business name"
    assert validate({"domain": "x.com", "name": "X"}) == ""


def test_deterministic_profile(good_site):
    p = deterministic(good_site)
    assert p["name"] == "Rosebank Dental"
    assert "a.fenn@example.com" in dict(p["emails"])
    assert p["phone"].startswith("+61")
    assert "Chatswood" in p["address"]


def test_role_rank_prefers_owner():
    assert role_rank("Practice Owner") < role_rank("Practice Manager") < role_rank("Receptionist")


def test_pattern_guess_only_when_no_personal_email():
    people = [{"name": "Alice Fenn", "role": "Owner"}]
    assert all(not c["guessed"] for c in candidate_emails(people, [("a.fenn@x.com", "u")], "x.com"))
    guessed = candidate_emails(people, [("info@x.com", "u")], "x.com")
    assert [c["email"] for c in guessed if c["guessed"]] == ["alice@x.com", "alice.fenn@x.com"]
