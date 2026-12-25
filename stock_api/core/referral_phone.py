"""推荐奖励台账使用的手机号标识。"""

import hmac
import re

from core.config import settings

VIRTUAL_CARRIER_PREFIXES = ("170", "171", "162", "165", "167")


def phone_ledger_hmac(phone: str | None) -> str:
    phone = str(phone or "").strip()
    if not re.fullmatch(r"1[3-9][0-9]{9}", phone):
        return ""
    key = settings.REFERRAL_PHONE_LEDGER_KEY or settings.SECRET_KEY
    return hmac.new(key.encode("utf-8"), f"phone_ledger:{phone}".encode("utf-8"), "sha256").hexdigest()


def verified_phone_ledger_hmac(user: dict) -> str:
    phone = str(user.get("phone") or "").strip()
    if not user.get("phone_verified_at") or phone.startswith(VIRTUAL_CARRIER_PREFIXES):
        return ""
    return phone_ledger_hmac(phone)
