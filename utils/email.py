import os
from email.message import EmailMessage

import aiosmtplib
from dotenv import load_dotenv

# Load .env variables
load_dotenv()


EMAIL_HOST = os.getenv("EMAIL_HOST")
EMAIL_PORT = os.getenv("EMAIL_PORT")
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS")
EMAIL_VERIFY_URL = os.getenv("EMAIL_VERIFY_URL")
EMAIL_RESET_PASSWORD_URL = os.getenv("EMAIL_RESET_PASSWORD_URL")


async def send_verification_email(user, token: str):
    verification_link = f"{EMAIL_VERIFY_URL}{token}"
    subject = "Verify your email"
    message = f"""
    Hi {user.first_name},

    Please verify your email by clicking on the link below:
    {verification_link}

    If you did not request this, please ignore this email.
    """

    email_message = EmailMessage()
    email_message["From"] = EMAIL_HOST_USER
    email_message["To"] = user.email
    email_message["Subject"] = subject
    email_message.set_content(message)

    await aiosmtplib.send(
        email_message,
        hostname=EMAIL_HOST,
        port=EMAIL_PORT,
        username=EMAIL_HOST_USER,
        password=EMAIL_HOST_PASSWORD,
        start_tls=EMAIL_USE_TLS.lower() == "true",
    )


async def send_reset_password_email(user, token: str):
    reset_link = f"{EMAIL_RESET_PASSWORD_URL}{token}"
    subject = "Reset your password"
    message = f"""
    Hi {user.first_name},

    You requested a password reset. Click the link below to reset your password:
    {reset_link}

    If you did not request this, you can safely ignore this email.
    """

    email_message = EmailMessage()
    email_message["From"] = EMAIL_HOST_USER
    email_message["To"] = user.email
    email_message["Subject"] = subject
    email_message.set_content(message)

    await aiosmtplib.send(
        email_message,
        hostname=EMAIL_HOST,
        port=EMAIL_PORT,
        username=EMAIL_HOST_USER,
        password=EMAIL_HOST_PASSWORD,
        start_tls=EMAIL_USE_TLS.lower() == "true",
    )
