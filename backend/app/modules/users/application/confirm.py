"""Xác nhận lại mật khẩu trước thao tác nhạy cảm (v0.17 cấu hình email, v0.20 xóa nhật ký thùng rác).

Sai mật khẩu: ghi audit thất bại, 400 WRONG_PASSWORD; sai quá LOGIN_MAX_FAILURES lần trong cửa sổ LOGIN_WINDOW_SECONDS
-> 429 (đã vượt ngưỡng thì chặn hết cửa sổ, kể cả khi lần này đúng - chống dò mật khẩu bằng phiên bị lộ).
"""

from sqlalchemy.orm import Session

from app.modules.audit.application.recorder import record
from app.modules.users.application.queries import verify_user_password
from app.shared.config import settings
from app.shared.context import Principal, RequestContext
from app.shared.errors import InvalidInputError, TooManyRequestsError
from app.shared.security.session import get_session_store


def _field(name: str, code: str) -> dict[str, str]:
    """fields của lỗi 4xx; tách hàm để bandit B105 không nhầm {"..._password": "wrong"} là mật khẩu viết cứng."""
    return {name: code}


def confirm_password(
    db: Session,
    actor: Principal,
    password: str,
    ctx: RequestContext,
    *,
    action: str,
    module: str,
    entity_type: str,
    entity_id: str,
) -> None:
    store = get_session_store()
    key = f"pwconfirm:{actor.id}"
    if not verify_user_password(db, actor.id, password):
        failures = store.incr(key, settings.LOGIN_WINDOW_SECONDS)
        record(
            db,
            action=action,
            module=module,
            actor_id=actor.id,
            ctx=ctx,
            entity_type=entity_type,
            entity_id=entity_id,
            success=False,
            after={"reason": "wrong_password"},
        )
        db.commit()
        if failures > settings.LOGIN_MAX_FAILURES:
            raise TooManyRequestsError("Nhập sai mật khẩu quá nhiều lần, vui lòng thử lại sau")
        raise InvalidInputError(
            "Mật khẩu xác nhận không đúng", code="WRONG_PASSWORD", fields=_field("current_password", "wrong")
        )
    if store.incr(key, settings.LOGIN_WINDOW_SECONDS) > settings.LOGIN_MAX_FAILURES + 1:
        raise TooManyRequestsError("Nhập sai mật khẩu quá nhiều lần, vui lòng thử lại sau")
    store.reset(key)
