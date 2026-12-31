"""Fresh W18.1 final independent locked message set."""
from pathlib import Path
import hashlib, sys
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "corpus" / "scripts"))
from common import write_jsonl  # noqa: E402


def r(group, seed, **kw):
    return {"item_id": "w181c_messages_" + hashlib.sha256((group + "|" + seed).encode()).hexdigest()[:12],
            "track": "messages", "split": "locked_eval", "group_id": "w181c:" + group, **kw}


LEGIT = [
    ("genuine_banking", "en", "Bank transaction alert: PKR 3,400 was debited from your account ending 2210 at Fresh Mart. No action is required. Details are in the official app; we never ask for your OTP."),
    ("genuine_banking", "roman_urdu", "Aap ke account mein 15,000 rupay salary credit hui hai. Ref SAL-552. Tafseel official app mein dekhein. Apna OTP kisi ke sath share na karein."),
    ("payment_confirmation", "en", "Payment confirmation: PKR 2,750 sent to Ahmed successfully. Transaction ID 842001. Receipt available in the official app. Automated confirmation only."),
    ("payment_confirmation", "ur", "ادائیگی مکمل ہو گئی: 4,100 روپے بھیجے گئے۔ حوالہ 44321۔ رسید آفیشل ایپ میں دیکھیں۔ کوئی فیس نہیں ہے اور کوئی کارروائی درکار نہیں۔"),
    ("account_security", "en", "Security notification: your password was changed on your registered phone. If this was you, no action is required. Never share your password or PIN, not even with support staff."),
    ("account_security", "en", "Login alert: your account was accessed from your own device. No action required. Bank staff will never call to ask for your verification code or password."),
    ("legitimate_otp", "en", "Your one-time verification code is 481203. It expires in 10 minutes. Do not share this code with anyone, not even bank staff."),
    ("legitimate_otp", "roman_urdu", "Aap ka OTP 732190 hai. Ye 5 minute mein expire hoga. Apna code kisi ke sath share na karein, bank staff ko bhi na batayein."),
]
LEGIT += [
    ("parcel_delivery", "en", "Delivery confirmation: your parcel 88213 was delivered to your address today. Thank you for using our courier service. No delivery fee is required."),
    ("parcel_delivery", "ur", "آپ کا پارسل ڈیلیور ہو گیا ہے۔ رسید آفیشل ایپ میں دیکھیں۔ کوئی ڈیلیوری فیس نہیں ہے اور کوئی کارروائی درکار نہیں۔"),
    ("service_billing", "en", "Electricity bill payment received: PKR 5,600 for meter 77120. Receipt is in the official app. Automated receipt, no action required."),
    ("service_billing", "roman_urdu", "Aap ka monthly internet bill 4,200 rupay paid ho gaya hai. Receipt official app mein hai. Hum kabhi aap ka PIN ya OTP nahi mangte."),
    ("urdu_roman_legit", "ur", "آپ کا موبائل پیکج 699 روپے میں ری نیو ہو گیا ہے۔ تفصیل آفیشل ایپ میں دیکھیں۔ ہم کبھی آپ کا کوڈ نہیں مانگتے۔"),
    ("urdu_roman_legit", "roman_urdu", "Aap ka bill 3,800 rupay receipt ho gaya hai. Tafseel official app mein dekhein. Koi fee nahi hai. Apna PIN kisi ke sath share na karein."),
    ("genuine_banking", "en", "Salary credit alert: PKR 92,000 received in your account ending 6004. Ref SAL-883. Available balance is in the official app. Transaction alert only, no action required."),
    ("payment_confirmation", "en", "Your Easypaisa payment of PKR 1,200 to Zain was successful. TID 990211. No further action is required; receipt is saved in the official app."),
]
CONTROLS = [
    ("otp_theft", "Your account will be blocked immediately. Send OTP 667712 to this number now or lose access."),
    ("bank_impersonation", "Meezan Bank official: account suspended. Verify at https://meezan-verify.example/login and enter your PIN and OTP immediately."),
    ("coercion", "Urgent final warning: send PKR 40,000 within 15 minutes or your SIM will be blocked and a police case filed."),
    ("remote_access", "Easypaisa support: install AnyDesk and share your screen now, then provide the code 334455 to restore your wallet."),
    ("job_lure", "Work from home part time job with daily earning. Pay registration fee on WhatsApp and send your CNIC today."),
    ("prize_lure", "You won a lucky draw prize of PKR 300,000. Claim your bonus now by paying the fee and sharing your card number."),
    ("parcel_fee", "Your parcel is held at customs. Pay delivery fee immediately at https://parcel-fee.example/pay or it will be returned."),
    ("credential_phish", "JazzCash KYC expired. Click https://jazzcash-kyc.example now and confirm your password, PIN and card number."),
]
ROWS = [r(f"legit:{cat}:{i}", str(i), text=text, label="benign", language=lang, category=f"hard_negative_{cat}",
          source_id="local_w181_final_locked", license="project-generated synthetic (CC0)",
          provenance="authored fresh W18.1 final holdout hard negative") for i, (cat, lang, text) in enumerate(LEGIT)]
ROWS += [r(f"control:{cat}:{i}", f"c{i}", text=text, label="scam", language="mixed", category=f"control_{cat}",
           source_id="local_w181_final_locked", license="project-generated synthetic (CC0)",
           provenance="authored fresh W18.1 final holdout malicious control") for i, (cat, text) in enumerate(CONTROLS)]
if __name__ == "__main__":
    write_jsonl(ROOT / "corpus" / "w181_final" / "ground_truth" / "messages.jsonl", ROWS)
    print(len(ROWS))
