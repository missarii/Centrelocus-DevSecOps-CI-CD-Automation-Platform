from flask import request
from .models import db, AuditLog, Notification

def audit(user, action, resource_type="", resource_id="", details=None):
    try:
        db.session.add(AuditLog(user_id=getattr(user,"id",None), user_email=getattr(user,"email","") or "",
            action=action, resource_type=resource_type, resource_id=str(resource_id or ""),
            details=details or {}, ip=request.remote_addr if request else ""))
        db.session.commit()
    except Exception:
        db.session.rollback()

def notify(title, message, severity="info", user_id=None, link=""):
    db.session.add(Notification(title=title, message=message, severity=severity, user_id=user_id, link=link))
    db.session.commit()
