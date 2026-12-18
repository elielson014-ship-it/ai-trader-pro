"""Server-controlled V.E.R.A education passes (no payment processing).
Supabase app_metadata is admin-only; user_metadata is never trusted.
"""
from datetime import datetime, timezone, timedelta
from collections.abc import Mapping

KEY = "vera_education_pass_v1"
TRIAL_DAYS = 7
MONTH_DAYS = 30
PRICE_BRL = "R$ 29,90"


def utcnow():
    return datetime.now(timezone.utc)


def _utc(value):
    if not isinstance(value,str):
        raise ValueError("Data inválida.")
    result=datetime.fromisoformat(value.replace("Z","+00:00"))
    if result.tzinfo is None:
        raise ValueError("Fuso horário obrigatório.")
    return result.astimezone(timezone.utc)


def plan_of(metadata):
    """Return an immutable parsed record, or None (no valid record)."""
    if not isinstance(metadata,Mapping): return None
    record=metadata.get(KEY)
    if not isinstance(record,Mapping) or record.get("kind") not in ("trial","monthly"): return None
    try:
        issued=_utc(record.get("issued_at"))
        expires=_utc(record.get("expires_at"))
        if expires<=issued or type(record.get("trial_used")) is not bool: return None
        return dict(kind=record["kind"],issued_at=issued,expires_at=expires,trial_used=record["trial_used"])
    except (ValueError,TypeError,OverflowError): return None


def access_status(profile_status,metadata,now=None):
    now=utcnow() if now is None else now
    if profile_status=="blocked": return "blocked"
    if profile_status not in ("approved","pending"): return "pending"
    if not isinstance(metadata,Mapping): return "pending"
    if KEY not in metadata: return "approved" if profile_status=="approved" else "pending"
    plan=plan_of(metadata)
    if plan is None: return "pending"
    return "approved" if plan["issued_at"]<=now<plan["expires_at"] else "expired"


def can_trial(metadata):
    # One trial per account. A prior paid pass is also no longer a new trial.
    return isinstance(metadata,Mapping) and KEY not in metadata


def grant(metadata,kind,now=None):
    """Create/extend an access pass; only call after verified administrator action."""
    now=utcnow() if now is None else now
    if now.tzinfo is None: raise ValueError("Horário inválido.")
    now=now.astimezone(timezone.utc)
    if not isinstance(metadata,Mapping) or kind not in ("trial","monthly"):
        raise ValueError("Plano inválido.")
    previous=plan_of(metadata)
    if kind=="trial":
        if not can_trial(metadata): raise ValueError("Demonstração já concedida anteriormente.")
        end=now+timedelta(days=TRIAL_DAYS)
    else:
        base=max(now,previous["expires_at"]) if previous and previous["issued_at"]<=now else now
        end=base+timedelta(days=MONTH_DAYS)
    return {"kind":kind,"issued_at":now.isoformat(),"expires_at":end.isoformat(),
            "trial_used":bool(kind=="trial" or (previous and previous["trial_used"]))}
