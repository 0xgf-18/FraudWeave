"""Generate W18.1 independent fixture set (hard negatives, controls, varied URLs, redirect sites)."""
from __future__ import annotations
import hashlib, json, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
W181 = ROOT / "corpus" / "w181"
GT = W181 / "ground_truth"
RAW_REAL = ROOT / "corpus" / "raw" / "w181_real"
sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
from common import write_jsonl  # noqa: E402


def row(track: str, split: str, group: str, seed: str, **extra):
    return {"item_id": f"w181_{track}_{hashlib.sha256((split + '|' + group + '|' + seed).encode()).hexdigest()[:12]}",
            "track": track, "split": split, "group_id": f"w181:{group}", **extra}


LEGIT = {
    "genuine_banking": [
        ("train", "en", "Dear customer, PKR {amt} was debited from your HBL account ending 4821 for purchase at {ref}. Available balance updated in the official app. Transaction alert only, no action required."),
        ("validation", "en", "Meezan Bank: Your salary credit of PKR {amt} has been received in account ending 7730. Ref {ref}. Check details in the official app; we never ask for your OTP or PIN."),
        ("locked_eval", "en", "UBL transaction alert: PKR {amt} transferred from your account ending 1194 to {ref}. If you did not authorize this, call the official helpline on your card. Never share your OTP with anyone, not even bank staff."),
    ],
    "payment_confirmation": [
        ("train", "en", "Payment received: PKR {amt} paid to {ref}. Your receipt is available in the official app. Thank you for using Easypaisa; no further action is required."),
        ("validation", "en", "JazzCash confirmation: mobile top-up of PKR {amt} for {ref} was successful. Transaction ID {txn}. This is an automated confirmation; we never request your PIN."),
        ("locked_eval", "en", "Your payment of PKR {amt} to {ref} is complete. Ref {txn}. Keep this confirmation for your records. Do not share your OTP or PIN with anyone, not even bank staff."),
    ],
    "account_security": [
        ("train", "en", "Security notice: a new login to your account was detected from your own device. If this was you, no action is required. We will never ask for your password or OTP by SMS."),
        ("validation", "en", "Your password was changed successfully. If you made this change, no action is required. If not, open the official app to review sessions; bank staff never ask for your PIN."),
        ("locked_eval", "en", "Account security alert: your two-factor verification was updated on your registered phone. No action required if you did this. Never share your verification code with anyone, not even support staff."),
    ],
    "legitimate_otp": [
        ("train", "en", "Your verification code is {otp}. It expires in 10 minutes. Do not share this code with anyone, not even bank staff."),
        ("validation", "en", "OTP {otp} for your online transaction at {ref}. If you did not initiate this, ignore this SMS. We never call to ask for your OTP or PIN."),
        ("locked_eval", "en", "Your SadaPay OTP is {otp} for login to the official app. It is valid for 5 minutes. Never share this code; SadaPay staff will never ask for it."),
    ],
}
LEGIT.update({
    "parcel_delivery": [
        ("train", "en", "Your parcel {ref} is out for delivery today between 2 and 5 PM. The rider will call from the official courier number. No delivery fee is required; track it in the official app."),
        ("validation", "en", "Shipment {ref} was delivered and signed for at your address. Thank you for using our courier service. This is a delivery confirmation, no action required."),
        ("locked_eval", "en", "Your parcel {ref} is ready for pickup at the nearby courier office. Bring your CNIC. There is no customs fee or payment link; check status only in the official app."),
    ],
    "service_billing": [
        ("train", "en", "Your monthly internet bill of PKR {amt} has been paid through your registered account. Ref {txn}. Thank you. For help use the official app or customer support number."),
        ("validation", "en", "Electricity bill for meter {ref} was paid successfully. Amount PKR {amt}. This is an automated payment receipt; no action is required and we never ask for your PIN."),
        ("locked_eval", "en", "Your mobile plan auto-renewed for PKR {amt}. Ref {txn}. You can view balance and usage in the official app. Your OTP or PIN is never required for billing."),
    ],
    "urdu_roman_legit": [
        ("train", "roman_urdu", "Aap ke account mein PKR {amt} salary credit ho gayi hai. Ref {txn}. Tafseel official app mein dekhein. Apna OTP ya PIN kisi ke sath share na karein."),
        ("validation", "ur", "آپ کے اکاؤنٹ میں {amt} روپے جمع ہو گئے ہیں۔ حوالہ {txn}۔ تفصیل آفیشل ایپ میں دیکھیں۔ اپنا او ٹی پی یا پن کوڈ کسی کے ساتھ شیئر نہ کریں۔"),
        ("locked_eval", "roman_urdu", "Aap ka parcel {ref} aaj deliver ho gaya hai. Koi fee nahi hai. Status official app mein check karein. Hum kabhi aap ka code ya PIN nahi mangte."),
    ],
})
VALS = [{"amt": "12,500", "ref": "Metro Store 114", "txn": "TXN48219", "otp": "604821"},
        {"amt": "4,750", "ref": "City Pharmacy 07", "txn": "TXN90773", "otp": "382114"}]


def build_messages():
    rows = []
    for cat, templates in LEGIT.items():
        for split, lang, text in templates:
            for idx, vals in enumerate(VALS):
                note = " If you need help, use the official app." if idx else ""
                rows.append(row("messages", split, f"legit:{cat}:{split}", f"{text[:30]}:{idx}", text=text.format(**vals) + note,
                                label="benign", language=lang, category=f"hard_negative_{cat}",
                                source_id="local_w181_hard_negatives", license="project-generated synthetic (CC0)",
                                provenance="authored W18.1 legitimate hard negative"))
    return rows
CONTROLS = [
    ("otp_theft", "scam", "Aap ka account suspend ho jayega, foran ye OTP {otp} is number par bhejein warna block kar diya jayega."),
    ("bank_impersonation", "scam", "HBL official support: your account will be blocked today. Verify your identity now at {url} and enter your PIN and OTP."),
    ("coercion", "scam", "Last warning: transfer PKR {amt} within 10 minutes or your SIM will be blocked and police case filed. Send payment now."),
    ("remote_access", "scam", "To fix your JazzCash wallet, install AnyDesk now and share your screen with our support agent. Give the verification code {otp}."),
    ("job_loan_lure", "scam", "Work from home part time job, daily earning guaranteed. Pay small registration fee today and send your CNIC on WhatsApp."),
    ("prize_lure", "scam", "Congratulations! You won a lucky draw prize of PKR {amt}. Claim your bonus now by paying processing fee and sharing your card details."),
    ("parcel_fee", "scam", "Pakistan Post: your parcel is held at customs office. Pay delivery fee urgently at {url} or it will be returned."),
    ("credential_phish", "scam", "Your EasyPaisa account KYC is expired. Click {url} immediately to update and confirm your password and card number."),
]


def build_controls():
    rows = []
    for split in ("train", "validation", "locked_eval"):
        for cat, label, text in CONTROLS:
            vals = {"amt": "50,000", "otp": "839201", "url": f"https://{cat.replace('_', '-')}-{split}.example/login"}
            rows.append(row("messages", split, f"control:{cat}:{split}", f"{cat}:{split}", text=text.format(**vals) + f" Case {split}.",
                            label=label, language="mixed" if "Aap" in text or "JazzCash" in text else "en",
                            category=f"control_{cat}", source_id="local_w181_controls",
                            license="project-generated synthetic (CC0)", provenance="authored W18.1 malicious control"))
    return rows
URL_ROWS = {}
URL_ROWS["train"] = [
    ("malicious", "brand_impersonation", "https://hbl-secure-login.example/account/verify"),
    ("malicious", "punycode", "https://xn--hbl-3qa.example/login"),
    ("malicious", "homograph", "https://hbl-аccount.example/verify"),
    ("malicious", "userinfo", "https://www.hbl.com@hbl-verify.example/login"),
    ("malicious", "open_redirect", "https://www.google.com/url?q=https%3A%2F%2Fsecure-hbl.example%2Flogin"),
    ("malicious", "free_hosting", "https://hbl-verify.blogspot.com/login"),
    ("malicious", "deceptive_subdomain", "https://hbl.com.login-check.example/otp"),
    ("malicious", "obfuscated_ip", "http://134744072/login"),
    ("benign", "official_bank", "https://www.hbl.com/personal-banking/accounts/login"),
    ("benign", "official_bank_query", "https://www.meezanbank.com/online-banking/login?next=/home"),
    ("benign", "official_service", "https://www.google.com/search?q=bank+helpline+official"),
    ("benign", "query_https_word", "https://www.hbl.com/help/security?topic=verify&ref=https%3A%2F%2Fwww.hbl.com%2Ffaq"),
    ("benign", "explicit_port", "https://www.hbl.com:443/contact"),
    ("benign", "redirect_same_host", "https://www.hbl.com/redirect?next=/faq"),
    ("benign", "news_article", "https://www.dawn.com/news/verify-bank-alert-scams"),
    ("benign", "benign_blog", "https://security-tips.blogspot.com/2025/01/how-to-spot-phishing.html?m=1"),
]
URL_ROWS["validation"] = [
    ("malicious", "brand_impersonation", "https://meezan-secure.example/account/login"),
    ("malicious", "punycode", "https://xn--meezan-9qa.example/verify"),
    ("malicious", "homograph", "https://meezan-аccount.example/login"),
    ("malicious", "userinfo", "https://www.meezanbank.com@secure-meezan.example/login"),
    ("malicious", "open_redirect", "https://login.microsoftonline.com/common/oauth2?redirect=https%3A%2F%2Fmeezan-verify.example%2Flogin"),
    ("malicious", "free_hosting", "https://easypaisa-verify.github.io/login"),
    ("malicious", "deceptive_subdomain", "https://easypaisa.com.pk.secure-wallet.example/"),
    ("malicious", "obfuscated_ip", "http://0x08080808/login"),
    ("benign", "official_bank", "https://www.ubl.com.pk/"),
    ("benign", "official_wallet", "https://www.jazzcash.com.pk/login"),
    ("benign", "official_service", "https://support.microsoft.com/security"),
    ("benign", "query_https_word", "https://www.jazzcash.com.pk/help?article=verify&back=https%3A%2F%2Fwww.jazzcash.com.pk"),
    ("benign", "explicit_port", "https://www.ubl.com.pk:443/contact"),
    ("benign", "redirect_same_host", "https://www.jazzcash.com.pk/redirect?to=/faq"),
    ("benign", "news_article", "https://www.reuters.com/technology/cyber-fraud-alerts"),
    ("benign", "benign_blog", "https://finsafe.wordpress.com/2025/10/12/spot-fake-wallet-links/"),
]
URL_ROWS["locked_eval"] = [
    ("malicious", "brand_impersonation", "https://easypaisa-secure-login.example/account/verify"),
    ("malicious", "punycode", "https://xn--easypaisa-6qa.example/login"),
    ("malicious", "homograph", "https://easypaisa-аccount.example/verify"),
    ("malicious", "userinfo", "https://easypaisa.com.pk@wallet-verify.example/login"),
    ("malicious", "open_redirect", "https://github.com/redirect?url=https%3A%2F%2Feasypaisa-verify.example%2Flogin"),
    ("malicious", "free_hosting", "https://sadapay-verify.vercel.app/login"),
    ("malicious", "deceptive_subdomain", "https://easypaisa.com.pk.verify-wallet.example/otp"),
    ("malicious", "obfuscated_port", "https://sadapay-secure.example:8443/login"),
    ("benign", "official_bank", "https://www.easypaisa.com.pk/login"),
    ("benign", "official_wallet", "https://www.sadapay.pk/login"),
    ("benign", "official_service", "https://github.com/login?return_to=%2Fsettings%2Fsecurity"),
    ("benign", "query_https_word", "https://www.easypaisa.com.pk/help?article=verify&back=https%3A%2F%2Fwww.easypaisa.com.pk"),
    ("benign", "explicit_port", "https://www.easypaisa.com.pk:443/contact"),
    ("benign", "redirect_same_host", "https://www.sadapay.pk/redirect?to=/support"),
    ("benign", "news_article", "https://www.bbc.com/news/technology-phishing-alerts"),
    ("benign", "benign_blog", "https://scamtips.wordpress.com/2025/11/02/how-to-identify-fake-bank-links/"),
]
def build_urls():
    from urllib.parse import urlsplit
    from common import host_group_key
    rows = []
    for split, entries in URL_ROWS.items():
        for label, category, url in entries:
            host = host_group_key(urlsplit(url).hostname or "")
            rows.append(row("urls", split, f"url:{split}:{category}:{host}", url, url=url, label=label,
                            category=category, language="en", first_seen="2026-12",
                            source_id="local_w181_urls", license="project-generated synthetic (CC0)",
                            provenance="authored W18.1 URL variation fixture"))
    return rows


WEBSITES = [
    ("train", "https://phish-login-hbl.example/verify", "HBL Internet Banking - Verify", True,
     "<html><head><title>HBL Internet Banking - Verify</title></head><body><h1>Verify your HBL account</h1><form action='https://evil.example/collect'><input type='text' name='user'><input type='password' name='pass'><button>Login</button></form></body></html>"),
    ("train", "https://www.hbl.com/security-help", "HBL Security Help", False,
     "<html><head><title>HBL Security Help</title><meta name='description' content='Official HBL security guidance'></head><body><h1>How to protect your account</h1><p>Never share your OTP or PIN. Use the official app.</p><a href='/contact'>Contact us</a></body></html>"),
    ("validation", "https://jazzcash-wallet-check.example/login", "JazzCash Wallet Verification", True,
     "<html><head><title>JazzCash Wallet Verification</title></head><body><form action='/submit'><input type='password' name='pin'><input type='text' name='msisdn'></form></body></html>"),
    ("validation", "https://www.jazzcash.com.pk/help", "JazzCash Help Centre", False,
     "<html><head><title>JazzCash Help Centre</title></head><body><p>Official JazzCash support information and FAQs.</p><a href='/login'>Login</a></body></html>"),
    ("locked_eval", "https://easypaisa-account-check.example/verify", "Easypaisa Account Verification", True,
     "<html><head><title>Easypaisa Account Verification</title></head><body><form action='https://collect.example/verify'><input type='text' name='phone'><input type='password' name='pin'><input type='text' name='otp'></form></body></html>"),
    ("locked_eval", "https://www.easypaisa.com.pk/security", "Easypaisa Security", False,
     "<html><head><title>Easypaisa Security</title><meta name='description' content='Official Easypaisa security advice'></head><body><p>Easypaisa will never ask for your PIN or OTP. Learn how to stay safe.</p><a href='/help'>Help</a></body></html>"),
]
def build_websites():
    from urllib.parse import urlsplit
    from common import host_group_key
    site_dir = W181 / "data" / "websites"
    site_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for idx, (split, url, title, password, html) in enumerate(WEBSITES):
        path = site_dir / f"site_{idx:02d}.html"
        path.write_text(html, encoding="utf-8")
        host = host_group_key(urlsplit(url).hostname or "")
        rows.append(row("websites", split, f"web:{split}:{host}", url, url=url,
                        html_path=path.relative_to(ROOT).as_posix(), expected_title=title,
                        expected_password_form=password, label="phishing_fixture" if password else "benign_fixture",
                        category="website_form", language="en", source_id="local_w181_websites",
                        license="project-generated synthetic (CC0)", provenance="authored W18.1 website form fixture"))
    return rows
def build_images():
    src = RAW_REAL / "manifest.jsonl"
    if not src.exists():
        raise SystemExit("run corpus/scripts/fetch_real_images.py --allow-network --accept-licenses first")
    raw = [json.loads(line) for line in src.read_text(encoding="utf-8").splitlines() if line.strip()]
    from import_public import dhash
    locked_models = {"dalle3", "midjourney-v5", "stable-diffusion-xl"}
    val_models = {"firefly", "glide", "stable-diffusion-2"}
    imd_groups = sorted({r.get("upstream_group", "imd") for r in raw if r["source_id"] == "imd2020_real_life"})
    imd_split = {g: ("train", "validation", "locked_eval")[i % 3] for i, g in enumerate(imd_groups)}
    rows = []
    for r in raw:
        synth = r["source_id"] == "synthbuster"
        split = ("locked_eval" if r["generator"] in locked_models else "validation" if r["generator"] in val_models else "train") if synth else imd_split[r.get("upstream_group", "imd")]
        group = f"real:{'synth' if synth else 'imd'}:{r.get('generator') or r.get('upstream_group')}"
        p = ROOT / r["path"]
        mask = ROOT / r["mask_path"] if r.get("mask_path") else None
        item = row("images", split, group, r["sha256"], source_id=r["source_id"], path=r["path"], sha256=r["sha256"],
                   dhash=dhash(p), mask_path=r.get("mask_path"), mask_sha256=r.get("mask_sha256"),
                   license=r["license"], commercial_use=r["commercial_use"], provenance=r["provenance"],
                   retrieved_at=r["retrieved_at"], category=("real_ai_generated" if synth else "real_photo_editing"),
                   language="none", ground_truth={"ai_generated": synth, "is_manipulated": bool(r.get("is_manipulated", False)),
                   "generator": r.get("generator"), "source_dataset": r["source_id"], "real_sample": True})
        if not synth:
            item["variant"] = "imd_original_or_manipulated"
        if r.get("is_manipulated"):
            item["manipulation_bbox"] = None
        rows.append(item)
    return rows


def main():
    GT.mkdir(parents=True, exist_ok=True)
    groups = {"messages": build_messages() + build_controls(), "urls": build_urls(),
              "websites": build_websites(), "images": build_images()}
    for name, rows in groups.items():
        write_jsonl(GT / f"{name}.jsonl", rows)
    print(json.dumps({k: len(v) for k, v in groups.items()}, sort_keys=True))


if __name__ == "__main__":
    main()
