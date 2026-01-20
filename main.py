import json
import os
import smtplib
from dataclasses import dataclass
from email import message_from_bytes, policy
from email.message import EmailMessage
from imaplib import IMAP4_SSL
from pathlib import Path


@dataclass
class Config:
    info_keywords: list[str]
    join_keywords: list[str]
    unsubscribe_keywords: list[str]
    info_attachments: list[str]
    jotform_url: str
    unsubscribe_jotform_url: str
    reply_from_name: str
    subject_info: str
    subject_join: str
    subject_unsubscribe: str


@dataclass
class EmailCredentials:
    imap_host: str
    imap_user: str
    imap_password: str
    smtp_host: str
    smtp_port: int
    smtp_user: str
    smtp_password: str


class Intent:
    INFO = "info"
    JOIN = "join"
    UNSUBSCRIBE = "unsubscribe"
    NONE = "none"


def load_config(path: str) -> Config:
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    return Config(
        info_keywords=data["info_keywords"],
        join_keywords=data["join_keywords"],
        unsubscribe_keywords=data["unsubscribe_keywords"],
        info_attachments=data["info_attachments"],
        jotform_url=data["jotform_url"],
        unsubscribe_jotform_url=data["unsubscribe_jotform_url"],
        reply_from_name=data["reply_from_name"],
        subject_info=data["subject_info"],
        subject_join=data["subject_join"],
        subject_unsubscribe=data["subject_unsubscribe"],
    )


def load_credentials() -> EmailCredentials:
    return EmailCredentials(
        imap_host=os.environ["IMAP_HOST"],
        imap_user=os.environ["IMAP_USER"],
        imap_password=os.environ["IMAP_PASSWORD"],
        smtp_host=os.environ["SMTP_HOST"],
        smtp_port=int(os.environ.get("SMTP_PORT", "587")),
        smtp_user=os.environ["SMTP_USER"],
        smtp_password=os.environ["SMTP_PASSWORD"],
    )


def classify_intent(subject: str, body: str, config: Config) -> str:
    content = f"{subject} {body}".lower()
    if any(keyword in content for keyword in config.unsubscribe_keywords):
        return Intent.UNSUBSCRIBE
    if any(keyword in content for keyword in config.join_keywords):
        return Intent.JOIN
    if any(keyword in content for keyword in config.info_keywords):
        return Intent.INFO
    return Intent.NONE


def connect_imap(creds: EmailCredentials) -> IMAP4_SSL:
    imap = IMAP4_SSL(creds.imap_host)
    imap.login(creds.imap_user, creds.imap_password)
    imap.select("INBOX")
    return imap


def connect_smtp(creds: EmailCredentials) -> smtplib.SMTP:
    smtp = smtplib.SMTP(creds.smtp_host, creds.smtp_port)
    smtp.starttls()
    smtp.login(creds.smtp_user, creds.smtp_password)
    return smtp


def fetch_unseen_ids(imap: IMAP4_SSL) -> list[str]:
    status, data = imap.search(None, "UNSEEN")
    if status != "OK":
        return []
    return data[0].decode("utf-8").split()


def get_message_body(msg) -> str:
    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            if content_type == "text/plain":
                return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8")
    return msg.get_payload(decode=True).decode(msg.get_content_charset() or "utf-8")


def build_info_response(sender: str, config: Config, from_email: str) -> EmailMessage:
    message = EmailMessage()
    message["To"] = sender
    message["From"] = f"{config.reply_from_name} <{from_email}>"
    message["Subject"] = config.subject_info
    message.set_content(
        "¡Hola! Te compartimos la información solicitada para asociarte."
        " Si tienes dudas, responde a este correo."
    )

    for attachment_path in config.info_attachments:
        path = Path(attachment_path)
        if not path.exists():
            continue
        message.add_attachment(
            path.read_bytes(),
            maintype="application" if path.suffix == ".pdf" else "image",
            subtype="pdf" if path.suffix == ".pdf" else path.suffix.lstrip("."),
            filename=path.name,
        )

    return message


def build_join_response(sender: str, config: Config, from_email: str) -> EmailMessage:
    message = EmailMessage()
    message["To"] = sender
    message["From"] = f"{config.reply_from_name} <{from_email}>"
    message["Subject"] = config.subject_join
    message.set_content(
        "¡Genial! Para asociarte completa el formulario en el siguiente enlace:"
        f"\n\n{config.jotform_url}\n\n"
        "Cuando lo completes te contactaremos a la brevedad."
    )
    return message


def build_unsubscribe_response(sender: str, config: Config, from_email: str) -> EmailMessage:
    message = EmailMessage()
    message["To"] = sender
    message["From"] = f"{config.reply_from_name} <{from_email}>"
    message["Subject"] = config.subject_unsubscribe
    message.set_content(
        "Lamentamos que quieras desafiliarte. Completa este formulario:"
        f"\n\n{config.unsubscribe_jotform_url}\n\n"
        "Cuando lo recibamos confirmaremos la baja."
    )
    return message


def parse_message(raw_message: bytes) -> EmailMessage:
    return message_from_bytes(raw_message, policy=policy.default)


def process_message(imap: IMAP4_SSL, smtp: smtplib.SMTP, msg_id: str, config: Config, creds: EmailCredentials) -> None:
    status, data = imap.fetch(msg_id, "(RFC822)")
    if status != "OK":
        return
    raw_message = data[0][1]
    message = parse_message(raw_message)
    sender = message.get("From")
    subject = message.get("Subject", "")
    body = get_message_body(message)
    intent = classify_intent(subject, body, config)

    if intent == Intent.INFO:
        response = build_info_response(sender, config, creds.smtp_user)
        smtp.send_message(response)
    elif intent == Intent.JOIN:
        response = build_join_response(sender, config, creds.smtp_user)
        smtp.send_message(response)
    elif intent == Intent.UNSUBSCRIBE:
        response = build_unsubscribe_response(sender, config, creds.smtp_user)
        smtp.send_message(response)

    imap.store(msg_id, "+FLAGS", "\\Seen")


def main() -> None:
    config = load_config("config.json")
    creds = load_credentials()

    imap = connect_imap(creds)
    smtp = connect_smtp(creds)

    try:
        for msg_id in fetch_unseen_ids(imap):
            process_message(imap, smtp, msg_id, config, creds)
    finally:
        smtp.quit()
        imap.logout()


if __name__ == "__main__":
    main()
