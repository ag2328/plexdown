"""
Plex availability checker. Runs on a loop, hits PLEX_URL.
On transition to down: sends one email alert. Stops alerting until back up.
Includes simple logging so you can see what Railway observes.
"""
import os
import smtplib
import sys
import time
from datetime import datetime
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


def log(msg: str) -> None:
    """Print a timestamped log line (helps on Railway)."""
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    print(f"[{now}] {msg}", flush=True)


def is_plex_up() -> bool:
    if not PLEX_URL:
        log("PLEX_URL is not set")
        return False
    try:
        r = requests.get(PLEX_URL, timeout=10)
        log(f"Checked Plex: status={r.status_code}")
        return r.status_code in (200, 401)  # 401 = Plex is up but wants auth
    except Exception as e:
        log(f"Error checking Plex: {e}")
        return False


def send_alert():
    if not SMTP_HOST or not SMTP_USER or not SMTP_PASSWORD:
        log("SMTP not fully configured; skipping alert")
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
        log(f"Alert email sent to {ALERT_EMAIL}")
    except Exception as e:
        log(f"Failed to send alert email: {e}")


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
        log("Set PLEX_URL in environment")
        return

    log(f"Starting Plex checker. Interval={CHECK_INTERVAL_MINUTES} minute(s).")
    while True:
        up = is_plex_up()
        if up:
            if not last_was_up:
                log("Plex transitioned to UP")
            last_was_up = True
            alerted_for_current_downtime = False
        else:
            if last_was_up:
                log("Plex transitioned to DOWN; sending alert (once per downtime).")
                send_alert()
                alerted_for_current_downtime = True
            else:
                log("Plex still DOWN; alert already sent for this downtime.")
            last_was_up = False
        time.sleep(CHECK_INTERVAL_SECONDS)


if __name__ == "__main__":
    if "--test-email" in sys.argv:
        ok = send_test_email()
        if ok:
            print("Test email sent to", ALERT_EMAIL)
        sys.exit(0 if ok else 1)
    main()
