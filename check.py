"""
Plex availability checker. Runs on a loop, hits PLEX_URL.
On transition to down: sends one email alert. Stops alerting until back up.
"""
import os
import smtplib
import sys
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

import requests
from dotenv import load_dotenv

load_dotenv()

PLEX_URL = os.environ.get("PLEX_URL", "").strip()
CHECK_INTERVAL_MINUTES = int(os.environ.get("CHECK_INTERVAL_MINUTES", "5"))
CHECK_INTERVAL_SECONDS = CHECK_INTERVAL_MINUTES * 60

# Email alert (SMTP)
SMTP_HOST = os.environ.get("SMTP_HOST", "").strip()
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "").strip()
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "").strip()
ALERT_EMAIL = os.environ.get("ALERT_EMAIL", "").strip() or SMTP_USER

# In-memory state: True = we already sent an alert for the current downtime
alerted_for_current_downtime = False
last_was_up = True


def is_plex_up() -> bool:
    if not PLEX_URL:
        return False
    try:
        r = requests.get(PLEX_URL, timeout=10)
        return r.status_code in (200, 401)  # 401 = Plex is up but wants auth
    except Exception:
        return False


def send_alert():
    if not SMTP_HOST or not SMTP_USER or not SMTP_PASSWORD:
        return
    try:
        msg = MIMEMultipart()
        msg["Subject"] = "Plex is down"
        msg["From"] = SMTP_USER
        msg["To"] = ALERT_EMAIL
        msg.attach(MIMEText("Plex appears to be unreachable. Check your server.", "plain"))
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as smtp:
            smtp.starttls()
            smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.sendmail(SMTP_USER, ALERT_EMAIL, msg.as_string())
    except Exception:
        pass


def send_test_email() -> bool:
    """Send a single test email. Returns True if sent, False otherwise."""
    if not SMTP_HOST or not SMTP_USER or not SMTP_PASSWORD:
        print("Set SMTP_HOST, SMTP_USER, and SMTP_PASSWORD in .env")
        return False
    try:
        msg = MIMEMultipart()
        msg["Subject"] = "Plex checker – test"
        msg["From"] = SMTP_USER
        msg["To"] = ALERT_EMAIL
        msg.attach(MIMEText("This is a test. Your Plex-down email alert is working.", "plain"))
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=10) as smtp:
            smtp.starttls()
            smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.sendmail(SMTP_USER, ALERT_EMAIL, msg.as_string())
        return True
    except Exception as e:
        print(f"Failed to send test email: {e}")
        return False


def main():
    global alerted_for_current_downtime, last_was_up
    if not PLEX_URL:
        print("Set PLEX_URL in .env")
        return
    while True:
        up = is_plex_up()
        if up:
            last_was_up = True
            alerted_for_current_downtime = False
        else:
            if last_was_up:
                send_alert()
                alerted_for_current_downtime = True
            last_was_up = False
        time.sleep(CHECK_INTERVAL_SECONDS)


if __name__ == "__main__":
    if "--test-email" in sys.argv:
        ok = send_test_email()
        if ok:
            print("Test email sent to", ALERT_EMAIL)
        sys.exit(0 if ok else 1)
    main()
