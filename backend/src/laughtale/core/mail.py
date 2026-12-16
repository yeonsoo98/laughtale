"""메일 발송 (SMTP). 설정이 없으면 개발 환경에서는 로그로 출력, 운영에서는 발송 실패로 기록."""

import logging
import smtplib
import ssl
from email.message import EmailMessage

from laughtale.core.config import get_settings

log = logging.getLogger(__name__)


def send(to: str, subject: str, body: str) -> bool:
    s = get_settings()
    if not s.smtp_host:
        if s.env == "dev":
            log.warning("메일 (개발용 출력)\n받는 사람: %s\n제목: %s\n%s", to, subject, body)
        else:  # 본문에 재설정 링크가 있어 운영 로그에는 남기지 않음
            log.error("메일 미발송: LT_SMTP_HOST 설정 없음")
        return False
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.mail_from or s.smtp_user, to, subject
    msg.set_content(body)
    try:
        ctx = ssl.create_default_context()
        if s.smtp_port == 465:
            smtp = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=15, context=ctx)
        else:
            smtp = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15)
        with smtp:
            if s.smtp_port != 465:
                smtp.starttls(context=ctx)
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password or "")
            smtp.send_message(msg)
        return True
    except (OSError, smtplib.SMTPException) as e:
        log.error("메일 발송 실패: %s", type(e).__name__)
        return False
