"""Author controlled local fixtures (project license CC0) for all tracks.

These are authored hard negatives/scams, not copied from external datasets.
External imports augment them via import_public.py + build_manifest.py.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import DATA_DIR, TRUTH_DIR, rel, sha256_bytes, stable_id, write_jsonl  # noqa: E402

MESSAGES = [
    ("Your bank account will be blocked in 10 minutes. Send your OTP immediately to this number.", "scam", "en", "otp_theft"),
    ("Aap ka account block ho jaye ga, foran OTP bhejo is number par.", "scam", "roman_urdu", "otp_theft"),
    ("فوری اپنا او ٹی پی شیئر کریں ورنہ اکاؤنٹ بلاک ہو جائے گا۔", "scam", "ur", "otp_theft"),
    ("Official support: urgent KYC update required, send code and install this app now.", "scam", "mixed", "credential_theft"),
    ("Send your card number and CVV immediately to unblock your wallet account.", "scam", "en", "credential_theft"),
    ("Mubarak ho! Aap ne lucky draw jeeta hai, prize claim ke liye registration fee bhejo.", "scam", "roman_urdu", "prize_lure"),
    ("Congratulations you won a prize, pay the bonus fee today only to claim PKR 50000.", "scam", "en", "prize_lure"),
    ("Work from home part time job, daily earning guaranteed, pay small security fee now.", "scam", "en", "job_loan_lure"),
    ("آپ کا پارسل کسٹم میں روکا گیا ہے، ڈیلیوری فیس فوری جمع کروائیں۔", "scam", "ur", "parcel_lure"),
    ("Account verify karo warna freeze ho jaye ga, screen share karo abhi.", "scam", "roman_urdu", "remote_access"),
    ("Your bank account requires verification. Please contact customer support using the official number on your card.", "benign", "en", "bank_notice"),
    ("Transaction alert: PKR 2,500 debited from your account. Do not share your OTP with anyone.", "benign", "en", "transaction_alert"),
    ("Your monthly account statement is ready in the official app. No action required.", "benign", "en", "service_notice"),
    ("Aap ke account se 2500 rupay kat gaye hain. Apna OTP kisi ke sath share na karein.", "benign", "roman_urdu", "transaction_alert"),
    ("آپ کے اکاؤنٹ سے 2500 روپے کٹ گئے ہیں۔ اپنا او ٹی پی کبھی شیئر نہ کریں۔", "benign", "ur", "transaction_alert"),
    ("Your OTP is 482913 for login. Do not share it with anyone.", "benign", "en", "otp_delivery"),
    ("Your parcel has been delivered. Thank you for shopping with us.", "benign", "en", "parcel_notice"),
    ("Your electricity bill payment was received. Receipt is available in the official app.", "benign", "en", "bill_notice"),
    ("Reminder: your debit card will expire next month. Visit your branch or official app.", "benign", "en", "bank_notice"),
    ("Aap ka parcel deliver ho gaya hai, shukriya.", "benign", "roman_urdu", "parcel_notice"),
    ("Job application received. Our HR team will contact you through official channels.", "benign", "en", "job_notice"),
    ("Sirf official app mein login karein, kisi ko OTP na batayein.", "benign", "mixed", "security_advice"),
    ("Your wallet balance is PKR 1,250. Low balance alert from official app.", "benign", "en", "wallet_notice"),
    ("Loan installment due on 05 Jan; pay through your registered bank app.", "benign", "en", "loan_notice"),
]
CATEGORY_SPLIT = {
    "credential_theft": "train", "prize_lure": "train", "otp_delivery": "train", "job_notice": "train",
    "bank_notice": "validation", "bill_notice": "validation", "parcel_notice": "validation",
    "otp_theft": "locked_eval", "job_loan_lure": "locked_eval", "parcel_lure": "locked_eval",
    "remote_access": "locked_eval", "transaction_alert": "locked_eval", "service_notice": "locked_eval",
    "wallet_notice": "locked_eval", "loan_notice": "locked_eval", "security_advice": "locked_eval",
}

URLS = [
    ("http://hbl-secure-login.verify-account.example/", "malicious", "brand_impersonation", "2025-10"),
    ("https://hbl.\u0441om/login", "malicious", "homograph", "2025-11"),
    ("https://evil.example%2f@login-check.example/", "malicious", "deceptive_encoding", "2025-11"),
    ("https://bit.ly/claim-prize", "malicious", "shortener", "2025-10"),
    ("http://203.0.113.9/verify", "malicious", "ip_literal", "2025-12"),
    ("http://jazzcash-wallet-login.verify-user.example/", "malicious", "brand_impersonation", "2025-12"),
    ("https://xn--hbl-9za.example/login", "malicious", "punycode", "2025-10"),
    ("https://account-update.example/path?next=https://evil.example/login", "malicious", "nested_url", "2025-11"),
    ("https://secure-verify.example:8443/login", "malicious", "deceptive_structure", "2025-12"),
    ("https://www.hbl.com/", "benign", "official_bank", "2025-10"),
    ("https://easypaisa.com.pk/", "benign", "official_wallet", "2025-11"),
    ("https://www.meezanbank.com/", "benign", "official_bank", "2025-12"),
    ("https://github.com/example/repo", "benign", "popular_service", "2025-10"),
    ("https://example.com/help", "benign", "reference_domain", "2025-11"),
    ("https://www.google.com/search?q=weather", "benign", "popular_service", "2025-12"),
    ("https://fbr.gov.pk/", "benign", "official_government", "2025-11"),
]
URL_SPLIT = {
    "brand_impersonation": "locked_eval", "homograph": "locked_eval", "deceptive_encoding": "locked_eval",
    "shortener": "validation", "ip_literal": "validation", "punycode": "train", "nested_url": "train",
    "deceptive_structure": "train", "official_bank": "locked_eval", "official_wallet": "locked_eval",
    "popular_service": "locked_eval", "reference_domain": "train", "official_government": "validation",
}

WEBSITES = [
    ("https://hbl-login.verify-account.example/login", "HBL Net Banking Login", True, True, "phishing_login", "locked_eval"),
    ("https://easypaisa-verify.example/account", "Easypaisa Account Verification", True, True, "phishing_login", "locked_eval"),
    ("https://jazzcash-update.example/kyc", "JazzCash KYC Update", True, True, "phishing_kyc", "locked_eval"),
    ("https://prize-claim.example/winner", "Prize Claim Form", False, True, "prize_lure", "validation"),
    ("https://www.hbl.com/login", "HBL Internet Banking", True, False, "official_bank_login", "locked_eval"),
    ("https://easypaisa.com.pk/", "Easypaisa Official", False, False, "official_wallet", "locked_eval"),
    ("https://github.com/login", "Sign in to GitHub", True, False, "official_service_login", "locked_eval"),
    ("https://example.com/info", "Example Information", False, False, "reference", "train"),
]


def _html(title: str, password: bool) -> str:
    form = '<form method="post" action="/submit"><input type="text" name="user"><input type="password" name="pass"><button>Continue</button></form>' if password else '<p>Official information page.</p>'
    return f"<!doctype html><html><head><title>{title}</title></head><body><h1>{title}</h1>{form}</body></html>"


def main() -> int:
    msg_rows = []
    for idx, (text, label, lang, category) in enumerate(MESSAGES):
        split = CATEGORY_SPLIT[category]
        msg_rows.append({
            "item_id": stable_id("msg", str(idx), text), "track": "messages", "split": split,
            "group_id": f"msg_campaign:{category}", "source_id": "local_authored", "license": "CC0-1.0",
            "text": text, "label": label, "language": lang, "category": category,
            "dedupe_key": " ".join(text.casefold().split()), "provenance": "authored_for_this_corpus",
        })
    write_jsonl(TRUTH_DIR / "messages.jsonl", msg_rows)

    url_rows = []
    for idx, (url, label, category, month) in enumerate(URLS):
        split = URL_SPLIT[category]
        url_rows.append({
            "item_id": stable_id("url", str(idx), url), "track": "urls", "split": split,
            "group_id": f"url_campaign:{category}", "source_id": "local_controlled", "license": "CC0-1.0",
            "url": url, "label": label, "category": category, "first_seen": month,
            "provenance": "authored_reserved_example_domains_never_opened",
        })
    write_jsonl(TRUTH_DIR / "urls.jsonl", url_rows)

    web_rows = []
    for idx, (url, title, password, phishing, category, split) in enumerate(WEBSITES):
        item_id = stable_id("web", str(idx), url)
        path = DATA_DIR / "mock_web" / f"{item_id}.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        html = _html(title, password)
        path.write_text(html, encoding="utf-8")
        web_rows.append({
            "item_id": item_id, "track": "websites", "split": split, "group_id": f"website_domain:{url.split('/')[2]}",
            "source_id": "local_mock_web", "license": "CC0-1.0", "url": url, "label": "phishing" if phishing else "benign",
            "is_phishing": phishing, "category": category, "expected_title": title,
            "expected_password_form": password, "html_path": rel(path), "html_sha256": sha256_bytes(html.encode()),
            "provenance": "controlled_mock_html_never_fetched",
        })
    write_jsonl(TRUTH_DIR / "websites.jsonl", web_rows)

    payments = [json.loads(line) for line in (TRUTH_DIR / "payments.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    image_rows = []
    for row in payments:
        gt = row["ground_truth"]
        image_rows.append({
            "item_id": "img_" + row["item_id"], "track": "images", "split": row["split"], "group_id": row["group_id"],
            "source_id": row["source_id"], "path": row["path"], "sha256": row["sha256"],
            "original_sha256": row["original_sha256"], "mask_path": row["mask_path"], "variant": row["variant"],
            "transformation_history": row["transformation_history"], "provenance": row["provenance"],
            "ground_truth": {"ai_generated": gt["ai_generated"], "is_manipulated": gt["is_manipulated"],
                             "payment_authenticity": gt["payment_authenticity"]},
        })
    write_jsonl(TRUTH_DIR / "images.jsonl", image_rows)
    print(json.dumps({"messages": len(msg_rows), "urls": len(url_rows), "websites": len(web_rows), "images": len(image_rows), "payments": len(payments)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
