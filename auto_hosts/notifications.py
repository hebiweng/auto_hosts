from __future__ import annotations

import smtplib
from email.header import Header
from email.mime.text import MIMEText
from urllib.parse import quote

import requests

from .state import TaskState


def send_notice(state: TaskState, config: dict, title: str, content: str) -> None:
    if config["bark_enable"] == "1":
        try:
            title_part = quote(title)
            content_part = quote(content)
            url = f"{config['bark_api'].rstrip('/')}/{config['bark_key']}/{title_part}/{content_part}"
            requests.get(url, timeout=5)
            state.append_log("Bark 通知发送成功")
        except Exception as exc:
            state.append_log(f"Bark 通知发送失败：{exc}")

    if config["mail_enable"] == "1":
        try:
            msg = MIMEText(content, "plain", "utf-8")
            msg["Subject"] = Header(title, "utf-8")
            msg["From"] = config["mail_user"]
            msg["To"] = config["mail_to"]
            server = smtplib.SMTP_SSL(config["mail_smtp"], int(config["mail_port"]), timeout=10)
            try:
                server.login(config["mail_user"], config["mail_pwd"])
                server.sendmail(config["mail_user"], config["mail_to"], msg.as_string())
            finally:
                server.quit()
            state.append_log("邮件通知发送成功")
        except Exception as exc:
            state.append_log(f"邮件通知发送失败：{exc}")
