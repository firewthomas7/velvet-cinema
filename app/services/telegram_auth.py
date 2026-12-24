import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl


def verify_telegram_init_data(
    init_data: str,
    bot_token: str,
    max_age_seconds: int = 3600,
):
    if not init_data or not bot_token:
        return None

    try:
        parsed = dict(parse_qsl(
            init_data,
            keep_blank_values=True,
        ))

        received_hash = parsed.pop("hash", None)

        if not received_hash:
            return None

        data_check_string = "\n".join(
            f"{key}={value}"
            for key, value in sorted(parsed.items())
        )

        secret_key = hmac.new(
            b"WebAppData",
            bot_token.encode(),
            hashlib.sha256,
        ).digest()

        calculated_hash = hmac.new(
            secret_key,
            data_check_string.encode(),
            hashlib.sha256,
        ).hexdigest()

        if not hmac.compare_digest(
            calculated_hash,
            received_hash,
        ):
            return None

        auth_date = int(parsed.get("auth_date", "0"))

        if auth_date <= 0:
            return None

        now = int(time.time())

        if auth_date > now + 30:
            return None

        if now - auth_date > max_age_seconds:
            return None

        user = json.loads(parsed["user"])

        if not isinstance(user.get("id"), int):
            return None

        return user

    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        return None
