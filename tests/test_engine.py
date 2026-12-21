from app.audit.catalog import CATALOG
from app.audit.checks import REGISTRY
from app.audit.engine import band, run_audit
from tests.conftest import GOOD_HOME, fetched, site


def test_every_catalog_check_has_an_implementation():
    assert set(REGISTRY) == {c["id"] for c in CATALOG["checks"]}


def test_good_site_scores_strong(good_site):
    r = run_audit(good_site, "Rosebank Dental")
    assert r["status"] == "done"
    assert r["score"] >= 80, [f for f in r["findings"] if f["impact"]]
    assert r["band"] == "Strong"
    assert r["confidence"] == "high"
    assert "Rosebank Dental" in r["opening_line"]


def test_blocked_bots_cap_the_score(blocked_site):
    r = run_audit(blocked_site, "X")
    assert r["score"] <= 35
    assert r["cap_reason"] == "AI retrieval bots are blocked"
    assert r["primary_findings"][0]["id"] in ("ACC-03", "ACC-02")  # the provable, high-impact finding leads


def test_js_shell_is_penalised_and_capped(js_shell_site):
    r = run_audit(js_shell_site, "Northstar")
    by = {f["id"]: f for f in r["findings"]}
    assert by["REN-01"]["earned"] == 0
    assert r["score"] <= 50  # the JS-shell cap; reason is only recorded when the cap actually lowers the score
    assert r["cap_reason"] == ("almost no content without JavaScript" if r["raw_score"] > 50 else "")


def test_scan_blocked_when_homepage_refuses_us():
    ctx = site("", status=403)
    r = run_audit(ctx, "X")
    assert r["status"] == "scan_blocked" and r["score"] is None


def test_same_input_same_score(good_site):
    assert run_audit(good_site)["score"] == run_audit(good_site)["score"]


def test_na_checks_leave_the_denominator():
    # a bare page with no forms/images: AGT-01, STR-05 are N/A, not failures
    ctx = site("<html><head><title>T</title></head><body><h1>Hi</h1><p>" + "word " * 200 + "</p></body></html>")
    by = {f["id"]: f for f in run_audit(ctx)["findings"]}
    assert by["AGT-01"]["status"] == "na" and by["STR-05"]["status"] == "na"


def test_bands():
    assert [band(s) for s in (0, 39, 40, 59, 60, 79, 80, 100)] == ["Critical", "Critical", "Weak", "Weak", "Fair", "Fair", "Strong", "Strong"]


def test_unreachable_home_is_not_scan_blocked():
    ctx = site(GOOD_HOME)
    ctx.pages[0].f.error, ctx.pages[0].f.status = "ConnectError: boom", None
    ctx.probes["browser"] = fetched("https://example.com/", GOOD_HOME)
    assert run_audit(ctx)["status"] == "unreachable"
    ctx.pages[0].f.error, ctx.pages[0].f.status = "", 500
    assert run_audit(ctx)["status"] == "unreachable"
