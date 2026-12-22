import os
import re
import requests
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


def _extract_email_address(value):
    if not value:
        return ""
    match = re.search(r'<([^>]+)>', value)
    return match.group(1).strip() if match else value.strip()


class MicrosoftGraphEmailBackend(BaseEmailBackend):
    """
    Django EmailBackend that sends emails via Microsoft Graph API
    using OAuth2 client credentials (works with Microsoft 365 Shared Mailboxes).
    """

    def _get_access_token(self, tenant_id, client_id, client_secret):
        token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        payload = {
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "https://graph.microsoft.com/.default",
            "grant_type": "client_credentials",
        }
        resp = requests.post(token_url, data=payload, timeout=15)
        if resp.status_code != 200:
            raise RuntimeError(
                f"Microsoft OAuth token error ({resp.status_code}): {resp.text[:300]}"
            )
        token = resp.json().get("access_token")
        if not token:
            raise RuntimeError("Microsoft OAuth response did not include access_token.")
        return token

    def send_messages(self, email_messages):
        if not email_messages:
            return 0

        tenant_id = getattr(settings, "MICROSOFT_TENANT_ID", None) or os.environ.get("MICROSOFT_TENANT_ID")
        client_id = getattr(settings, "MICROSOFT_CLIENT_ID", None) or os.environ.get("MICROSOFT_CLIENT_ID")
        client_secret = getattr(settings, "MICROSOFT_CLIENT_SECRET", None) or os.environ.get("MICROSOFT_CLIENT_SECRET")

        if not all([tenant_id, client_id, client_secret]):
            err = RuntimeError("Missing MICROSOFT_TENANT_ID, MICROSOFT_CLIENT_ID, or MICROSOFT_CLIENT_SECRET.")
            if not self.fail_silently:
                raise err
            print(f"MicrosoftGraphEmailBackend error: {err}")
            return 0

        try:
            access_token = self._get_access_token(tenant_id, client_id, client_secret)
        except Exception as exc:
            if not self.fail_silently:
                raise
            print(f"MicrosoftGraphEmailBackend token error: {exc}")
            return 0

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

        sent_count = 0
        default_sender = (
            getattr(settings, "DEFAULT_FROM_EMAIL", None)
            or getattr(settings, "EMAIL_HOST_USER", None)
            or os.environ.get("EMAIL_FROM")
            or os.environ.get("EMAIL_USER")
        )

        for message in email_messages:
            try:
                sender_email = _extract_email_address(message.from_email or default_sender)
                if not sender_email:
                    raise RuntimeError("No sender email address configured (EMAIL_FROM / EMAIL_USER).")

                # Prefer HTML alternative if present, otherwise plain text
                content_type = "Text"
                body_content = message.body or ""
                if getattr(message, "alternatives", None):
                    for alt_content, alt_mime in message.alternatives:
                        if alt_mime == "text/html":
                            content_type = "HTML"
                            body_content = alt_content
                            break

                graph_message = {
                    "subject": message.subject or "",
                    "body": {
                        "contentType": content_type,
                        "content": body_content,
                    },
                    "toRecipients": [
                        {"emailAddress": {"address": _extract_email_address(addr)}}
                        for addr in (message.to or [])
                        if _extract_email_address(addr)
                    ],
                }

                if message.cc:
                    graph_message["ccRecipients"] = [
                        {"emailAddress": {"address": _extract_email_address(addr)}}
                        for addr in message.cc
                        if _extract_email_address(addr)
                    ]

                if message.bcc:
                    graph_message["bccRecipients"] = [
                        {"emailAddress": {"address": _extract_email_address(addr)}}
                        for addr in message.bcc
                        if _extract_email_address(addr)
                    ]

                if message.reply_to:
                    graph_message["replyTo"] = [
                        {"emailAddress": {"address": _extract_email_address(addr)}}
                        for addr in message.reply_to
                        if _extract_email_address(addr)
                    ]

                send_url = f"https://graph.microsoft.com/v1.0/users/{sender_email}/sendMail"
                resp = requests.post(
                    send_url,
                    json={"message": graph_message, "saveToSentItems": True},
                    headers=headers,
                    timeout=15,
                )

                if resp.status_code in (200, 201, 202):
                    sent_count += 1
                else:
                    raise RuntimeError(
                        f"Microsoft Graph sendMail error ({resp.status_code}): {resp.text[:300]}"
                    )
            except Exception as exc:
                if not self.fail_silently:
                    raise
                print(f"MicrosoftGraphEmailBackend send error: {exc}")

        return sent_count

