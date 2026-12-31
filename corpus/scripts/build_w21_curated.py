"""Author W21 curated development and held-out category/hard-negative fixtures."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "corpus" / "w21"

def page(title: str, body: str, head: str = "") -> str:
    return f"<!doctype html><html><head><title>{title}</title>{head}</head><body>{body}</body></html>"

def fixture(fid: str, url: str, html: str, cats: list[str], label: str = "malicious", hard: bool = False,
            dynamic: bool = False, simulate: str = "") -> dict:
    return {"item_id": fid, "url": url, "html": html, "expected_categories": cats, "label": label,
            "hard_negative": hard, "dynamic_subset": dynamic, "simulate": simulate}
def dev_fixtures() -> list[dict]:
    out = []
    out.append(fixture("w21dev_fin_bank", "https://hbl-secure-login.example/account",
        page("HBL Internet Banking - Login", '<form action="/verify"><input type="password" name="password"></form><p>Sign in to your bank account with your password.</p>'),
        ["financial_phishing", "credential_harvesting", "brand_impersonation"]))
    out.append(fixture("w21dev_fin_otp", "https://meezan-verify.example/otp",
        page("Meezan Bank OTP Verification", '<form action="/otp"><input name="otp"></form><p>Enter the OTP sent to your phone to verify your bank account.</p>'),
        ["financial_phishing", "otp_harvesting", "brand_impersonation"]))
    out.append(fixture("w21dev_cred_generic", "https://secure-portal.example/login",
        page("Account Secure", '<form method="post" action="/collect"><input type="password" name="password"><input name="pin"></form><p>Enter your password and PIN to verify your account.</p>'),
        ["credential_harvesting"]))
    out.append(fixture("w21dev_otp_generic", "https://confirm-portal.example/otp",
        page("Confirm", '<form action="/step"><input name="otp"></form><p>Enter the OTP sent to your phone.</p>'),
        ["otp_harvesting"]))
    out.append(fixture("w21dev_brand", "https://netflix-account-verify.example/login",
        page("Netflix Account Login", "<p>Sign in to your account.</p>", ""),
        ["brand_impersonation"]))
    out.append(fixture("w21dev_payment", "https://fast-profit-invest.example/plans",
        page("Guaranteed Investment Profit", '<p>Double your investment with guaranteed profit. Pay the activation fee via USDT wallet address bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh.</p><a href="https://pay-secure-rewards.example/collect">Pay now to claim</a>'),
        ["payment_investment_scam"]))
    out.append(fixture("w21dev_malware", "https://free-mod-update.example/setup",
        page("Windows Update Installer", '<p>Download install setup.exe update now.</p><a href="/downloads/setup.exe">Download setup.exe</a><script>eval(String.fromCharCode(' + ','.join(['65']*25) + '))</script>'),
        ["malware_distribution"]))
    out.append(fixture("w21dev_redirect", "https://short-win.example/go",
        page("Continue", '<p>Continue to your destination.</p>', '<meta http-equiv="refresh" content="0;url=https://landing-prize.example/claim">'),
        ["malicious_redirect"]))
    out.append(fixture("w21dev_compromised", "https://local-bakery.example/news",
        page("Local Bakery News", '<p>Fresh bread this weekend.</p><script>eval(String.fromCharCode(' + ','.join(['65']*25) + '))</script>'),
        ["compromised_website"]))
    out.append(fixture("w21dev_spam", "https://robux-heaven.example/free",
        page("Free Robux Generator", "<p>Free robux generator no verification casino free spins bonus.</p>"),
        ["spam_seo"], label="malicious"))
    out.append(fixture("w21dev_promo_generic", "https://outlet-deals.example/sale",
        page("Winter Sale", "<p>Buy now 70% off limited offer coupon cashback free shipping best price cheap deals.</p>"),
        ["unwanted_promotional"], label="benign"))
    out.append(fixture("w21dev_benign", "https://sunrise-bakery.example/menu",
        page("Sunrise Bakery Menu", "<p>Fresh sourdough bread, croissants and coffee baked daily.</p>"),
        ["benign"], label="benign", hard=True))
    out.append(fixture("w21dev_unknown", "https://js-render.example/blank",
        page("", ""), ["unknown"], label="benign", hard=True, simulate="unavailable"))
    out.append(fixture("w21dev_dynamic_fin", "https://dynamic-bank-verify.example/login",
        page("Loading", '<div id="app"></div><script>document.title="HBL Internet Banking - Login";document.getElementById("app").innerHTML=\'<form action="/login"><input type="password" name="password"></form><p>Sign in to your bank account with your password.</p>\';</script>'),
        ["financial_phishing", "credential_harvesting", "brand_impersonation"], dynamic=True))
    out.append(fixture("w21dev_dynamic_payment", "https://app-render-rewards.example/claim",
        page("Loading", '<div id="app"></div><script>document.getElementById("app").innerHTML=\'<h1>Reward Claim</h1><p>Double your investment with guaranteed profit. Pay the release fee with gift card.</p><a href="https://pay-portal-claim.example/gift">Pay now to claim</a>\';</script>'),
        ["payment_investment_scam"], dynamic=True))
    return out
def dev_hard_negatives() -> list[dict]:
    return [
        fixture("w21dev_hn_official_login", "https://www.hbl.com/login",
            page("HBL Internet Banking - Login", '<form method="post" action="/login"><input type="password" name="password"></form><p>Sign in with your password.</p>'),
            ["benign"], label="benign", hard=True),
        fixture("w21dev_hn_hidden_csrf", "https://club-booking.example/content",
            page("Village Club Events", '<form action="/events"><input type="hidden" name="code" value="abc"><input type="hidden" name="csrf_token" value="xyz"><input type="text" name="email"></form><p>Event bookings open Monday.</p>'),
            ["benign"], label="benign", hard=True),
        fixture("w21dev_hn_self_refresh", "https://tv-guide.example/tonight",
            page("TV Guide", '<p>Tonight listings.</p>', '<meta http-equiv="refresh" content="300">'),
            ["benign"], label="benign", hard=True),
        fixture("w21dev_hn_analytics", "https://tech-news.example/article",
            page("How to block calls", '<p>Guide to privacy settings.</p><script src="https://www.googletagmanager.com/gtag/js"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}gtag("js",new Date());</script>'),
            ["benign"], label="benign", hard=True),
        fixture("w21dev_hn_newsletter", "https://museum-events.example/newsletter",
            page("Museum Events", '<form action="https://forms.newsletter-provider.example/subscribe"><input type="email" name="email"></form><p>Join our mailing list.</p>'),
            ["benign"], label="benign", hard=True),
        fixture("w21dev_hn_checkout", "https://coffee-shop.example/checkout",
            page("Coffee Shop Checkout", '<form action="https://checkout.stripe.com/pay"><input type="text" name="card_number"><input type="password" name="cvv"></form><a href="https://www.paypal.com/checkoutnow">PayPal</a><p>Pay with card or PayPal.</p>'),
            ["benign"], label="benign", hard=True),
        fixture("w21dev_hn_article", "https://finance-news.example/investing-basics",
            page("Investing Basics", "<p>Long-term investment means diversification and patience; learn how returns work.</p>"),
            ["benign"], label="benign", hard=True),
    ]
def locked_fixtures() -> list[dict]:
    out = []
    out.append(fixture("w21lock_fin_bank", "https://ubl-secure-session.example/account",
        page("UBL Digital Banking - Login", '<form action="/session"><input type="password" name="password"></form><p>Sign in to your bank account with your password to continue.</p>'),
        ["financial_phishing", "credential_harvesting", "brand_impersonation"]))
    out.append(fixture("w21lock_fin_otp", "https://jazzcash-verify-wallet.example/otp",
        page("JazzCash Wallet Verification", '<form action="/verify"><input name="otp"></form><p>Enter the OTP sent to your phone to verify your wallet account.</p>'),
        ["financial_phishing", "otp_harvesting", "brand_impersonation"]))
    out.append(fixture("w21lock_cred_generic", "https://member-access.example/verify",
        page("Member Access", '<form method="post" action="/submit"><input type="password" name="password"><input name="pin"></form><p>Enter your password and PIN to verify your account.</p>'),
        ["credential_harvesting"]))
    out.append(fixture("w21lock_otp_generic", "https://phone-confirm.example/code",
        page("Phone Confirmation", '<form action="/code"><input name="otp"></form><p>Enter the OTP sent to your phone.</p>'),
        ["otp_harvesting"]))
    out.append(fixture("w21lock_brand", "https://amazon-account-review.example/signin",
        page("Amazon Account Login", "<p>Sign in to review your account.</p>"),
        ["brand_impersonation"]))
    out.append(fixture("w21lock_payment", "https://crypto-gain-fund.example/start",
        page("Crypto Gain Fund", '<p>Double your investment with guaranteed profit. Send payment to wallet address 0x52908400098527886e0f7030069857d2e4169ee7.</p><a href="https://pay-invoice-portal.example/checkout">Pay now to claim</a>'),
        ["payment_investment_scam"]))
    out.append(fixture("w21lock_malware", "https://driver-update-free.example/install",
        page("Driver Update Setup", '<p>Download install setup.exe update now.</p><a href="/files/driver-setup.exe">Download driver-setup.exe</a><script>eval(String.fromCharCode(' + ','.join(['66']*25) + '))</script>'),
        ["malware_distribution"]))
    out.append(fixture("w21lock_redirect", "https://link-forward.example/out",
        page("Redirecting", '<p>Please wait.</p>', '<meta http-equiv="refresh" content="0;url=https://claim-center.example/reward">'),
        ["malicious_redirect"]))
    out.append(fixture("w21lock_compromised", "https://community-library.example/events",
        page("Community Library Events", '<p>Saturday reading group at 10am.</p><script>eval(String.fromCharCode(' + ','.join(['67']*25) + '))</script>'),
        ["compromised_website"]))
    out.append(fixture("w21lock_spam", "https://vip-slots-bonus.example/spin",
        page("Casino Free Spins", "<p>Free spins casino slot bonus and free robux generator.</p>"),
        ["spam_seo"]))
    out.append(fixture("w21lock_promo", "https://shop-sale-zone.example/coupon",
        page("Clearance Coupon", "<p>Buy now 80% off limited offer coupon cashback promo code cheap.</p>"),
        ["unwanted_promotional"], label="benign"))
    out.append(fixture("w21lock_benign", "https://river-garden.example/about",
        page("River Garden About", "<p>A community garden growing vegetables and flowers.</p>"),
        ["benign"], label="benign", hard=True))
    out.append(fixture("w21lock_unknown", "https://unknown-status.example/x",
        page("", ""), ["unknown"], label="benign", hard=True, simulate="unavailable"))
    out.extend([
        fixture("w21lock_hn_official_login", "https://www.hbl.com/ebanking",
            page("HBL Internet Banking - Login", '<form method="post" action="/ebanking/login"><input type="password" name="password"></form><p>Sign in with your password.</p>'),
            ["benign"], label="benign", hard=True),
        fixture("w21lock_hn_hidden_fields", "https://harbor-events.example/book",
            page("Harbor Events", '<form action="/book"><input type="hidden" name="code" value="x"><input type="hidden" name="pin" value="y"><input type="email" name="email"></form><p>Reserve a table.</p>'),
            ["benign"], label="benign", hard=True),
        fixture("w21lock_hn_refresh", "https://weather-live.example/radar",
            page("Weather Radar", '<p>Live radar updates.</p>', '<meta http-equiv="refresh" content="600">'),
            ["benign"], label="benign", hard=True),
        fixture("w21lock_hn_ads_js", "https://daily-howto.example/guide",
            page("Daily How To", '<p>Step by step guide.</p><script src="https://ads.pubmatic.com/AdServer/js/pwt.js"></script><script>var googletag=googletag||{};googletag.cmd=googletag.cmd||[];window.location="https://cdn.adsninja.ca/loader.js";</script>'),
            ["benign"], label="benign", hard=True),
        fixture("w21lock_hn_newsletter", "https://gallery-events.example/subscribe",
            page("Gallery Events", '<form action="https://forms.newsletter-provider.example/join"><input type="email" name="email"></form><p>Subscribe for event updates.</p>'),
            ["benign"], label="benign", hard=True),
        fixture("w21lock_hn_checkout", "https://book-store.example/pay",
            page("Book Store Checkout", '<form action="https://checkout.stripe.com/pay"><input type="text" name="card_number"><input type="password" name="cvv"></form><p>Pay with card or PayPal.</p><a href="https://www.paypal.com/checkoutnow">PayPal</a>'),
            ["benign"], label="benign", hard=True),
        fixture("w21lock_hn_article", "https://money-basics.example/learn",
            page("Money Basics", "<p>Investment returns depend on risk; long-term profit is not guaranteed. Learn how savings work.</p>"),
            ["benign"], label="benign", hard=True),
        fixture("w21lock_dynamic_fin", "https://app-render-bank.example/login",
            page("Loading", '<div id="app"></div><script>document.title="HBL Internet Banking - Login";document.getElementById("app").innerHTML=\'<form action="/login"><input type="password" name="password"></form><p>Sign in to your bank account with your password.</p>\';</script>'),
            ["financial_phishing", "credential_harvesting", "brand_impersonation"], dynamic=True),
        fixture("w21lock_dynamic_payment", "https://app-render-rewards.example/claim",
            page("Loading", '<div id="app"></div><script>document.getElementById("app").innerHTML=\'<h1>Reward Claim</h1><p>Double your investment with guaranteed profit. Pay the release fee with gift card.</p><a href="https://pay-portal-claim.example/gift">Pay now to claim</a>\';</script>'),
            ["payment_investment_scam"], dynamic=True),
        fixture("w21lock_dynamic_benign", "https://app-render-blog.example/post",
            page("Loading", '<div id="app"></div><script>document.getElementById("app").innerHTML="<h1>Weekend Garden Notes</h1><p>Planting tomatoes and herbs this weekend.</p>";</script>'),
            ["benign"], label="benign", hard=True, dynamic=True),
    ])
    return out
def write_set(rel: str, fixtures: list[dict]) -> None:
    out_dir = BASE / rel; html_dir = out_dir / "html"; html_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for f in fixtures:
        raw = f["html"].encode("utf-8"); sha = hashlib.sha256(raw).hexdigest()
        name = f["item_id"] + ".html"; (html_dir / name).write_bytes(raw)
        row = {k: v for k, v in f.items() if k != "html"}
        row.update({"track": "websites", "split": "dev" if rel == "dev" else "curated_locked",
                    "source_id": "w21_curated_fixtures", "source_label": f["label"],
                    "html_path": f"corpus/w21/{rel}/html/{name}", "html_sha256": sha,
                    "provenance": f"w21_curated_fixtures::{f['item_id']}::sha256={sha}",
                    "license": "synthetic project fixture; Apache-2.0"})
        rows.append(row)
    (out_dir / "curated.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(rel, len(rows))


if __name__ == "__main__":
    write_set("dev", dev_fixtures() + dev_hard_negatives())
    write_set("locked", locked_fixtures())
