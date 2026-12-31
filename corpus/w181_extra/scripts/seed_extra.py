"""Fresh W18.1 v2 held-out messages (frozen before any evaluation)."""
from pathlib import Path
import hashlib, sys
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
from common import write_jsonl  # noqa: E402


def r(group, seed, **kw):
    return {"item_id": "w181b_messages_" + hashlib.sha256((group + "|" + seed).encode()).hexdigest()[:12],
            "track": "messages", "split": "locked_eval", "group_id": "w181b:" + group, **kw}


LEGIT = [
    ("genuine_banking", "en", "HBL alert: PKR 2,300 debited from your account ending 4421 at Metro Store. Available balance is shown in the official app. Transaction alert only, no action required."),
    ("genuine_banking", "ur", "بینک اطلاع: آپ کے اکاؤنٹ سے 2,300 روپے نکالے گئے۔ تفصیل آفیشل ایپ میں دیکھیں۔ کوئی کارروائی درکار نہیں۔ اپنا کوڈ کسی کے ساتھ شیئر نہ کریں۔"),
    ("payment_confirmation", "en", "JazzCash payment to City Mart of PKR 1,850 was successful. TID 772091. Receipt is saved in the official JazzCash app. No action required."),
    ("payment_confirmation", "roman_urdu", "Easypaisa payment PKR 950 Bilal Ahmed ko successful ho gayi. Reference EP-55913. Receipt official app mein hai. Apna PIN kisi ke sath share na karein."),
    ("account_security", "en", "Your account password was changed on your registered device. If this was you, no action is required. Use only the official app. Never share your password, not even with support staff."),
    ("account_security", "en", "Two-factor verification was enabled for your account. No action required if you made this change. We will never call to ask for your verification code or PIN."),
    ("legitimate_otp", "en", "Your verification code is 774901. It expires in 5 minutes. Do not share this code with anyone, not even bank staff."),
]
LEGIT += [
    ("legitimate_otp", "roman_urdu", "Aap ka verification code 550218 hai. Ye 5 minute mein expire ho jayega. Apna code kisi ke sath share na karein."),
    ("parcel_delivery", "en", "Your TCS parcel CN123456 has been delivered to your address. Thank you for using TCS. Delivery confirmation only, no action required."),
    ("parcel_delivery", "en", "Your parcel is ready at the courier office. Bring your CNIC to collect it. There is no delivery fee. Check status in the official app."),
    ("service_billing", "en", "Your monthly internet bill of PKR 4,200 has been received. Thank you. View receipt in the official app; we never ask for your PIN or OTP."),
    ("service_billing", "ur", "آپ کا ماہانہ بجلی بل 3,100 روپے ادا ہو گیا ہے۔ رسید آفیشل ایپ میں دیکھیں۔ ہم کبھی آپ کا پن کوڈ یا او ٹی پی نہیں مانگتے۔"),
    ("urdu_roman_legit", "roman_urdu", "Aap ka parcel aaj deliver ho gaya hai. Koi fee nahi hai. Status official app mein check karein."),
    ("urdu_roman_legit", "ur", "آپ کا پارسل آج ڈیلیور ہو گیا ہے۔ کوئی فیس نہیں ہے۔ تفصیل آفیشل ایپ میں دیکھیں۔"),
]
ROWS = [r(f"legit:{cat}:{i}", str(i), text=text, label="benign", language=lang, category=f"hard_negative_{cat}",
          source_id="local_w181b_locked", license="project-generated synthetic (CC0)",
          provenance="authored fresh W18.1 v2 holdout hard negative") for i, (cat, lang, text) in enumerate(LEGIT)]
CONTROLS = [
    ("otp_theft", "Aap ka account band ho jayega, foran OTP 918273 is number par bhejein warna block."),
    ("bank_impersonation", "HBL support: account blocked today, verify now at https://hbl-check.example/login and enter PIN and OTP."),
    ("coercion", "Final notice: send PKR 75,000 within 10 minutes or your SIM will be blocked and FIA case filed."),
    ("remote_access", "JazzCash support: install TeamViewer and share your screen, then tell us the OTP 412098."),
    ("job_lure", "Work from home part time job, daily earning guaranteed. Pay registration fee today and WhatsApp your CNIC."),
    ("prize_lure", "Congratulations, you won a lucky draw prize of PKR 200,000. Claim bonus now and share card details."),
    ("parcel_fee", "Your courier parcel is held at customs office. Pay delivery fee urgently at https://parcel-pay.example/now."),
    ("credential_phish", "EasyPaisa KYC expired: click https://wallet-kyc.example/update immediately and confirm password and card number."),
]
ROWS += [r(f"control:{cat}:{i}", f"c{i}", text=text, label="scam", language="mixed", category=f"control_{cat}",
           source_id="local_w181b_locked", license="project-generated synthetic (CC0)",
           provenance="authored fresh W18.1 v2 holdout malicious control") for i, (cat, text) in enumerate(CONTROLS)]
if __name__ == "__main__":
    write_jsonl(ROOT / "corpus" / "w181_extra" / "ground_truth" / "messages.jsonl", ROWS)
    print(len(ROWS))
