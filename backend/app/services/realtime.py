from flask import request
from flask_jwt_extended import decode_token
from flask_socketio import join_room, disconnect
from app.extensions import socketio, db
from app.models import User, Notification
from app.authz import get_authorized_customer_ids


def register_socketio_handlers():
    @socketio.on("connect")
    def on_connect(auth=None):
        token = None
        if isinstance(auth, dict):
            token = auth.get("token")
        if not token:
            token = request.args.get("token")
        if not token:
            disconnect()
            return False
        try:
            decoded = decode_token(token)
            user_id = int(decoded["sub"])
        except Exception:
            disconnect()
            return False

        user = db.session.get(User, user_id)
        if not user or not user.is_active:
            disconnect()
            return False

        join_room(f"user:{user.id}")
        join_room(f"portal:{user.portal_type}")

        allowed = get_authorized_customer_ids(user)
        if allowed is None:
            join_room("internal:all")
        elif user.portal_type == "customer":
            for cid in allowed:
                join_room(f"customer:{cid}:public")
        else:
            for cid in allowed:
                join_room(f"customer:{cid}:public")
                join_room(f"customer:{cid}:internal")
        return True


def emit_entity_event(event_name, payload, customer_id=None, customer_safe=True):
    """
    Broadcasts real-time updates ONLY to rooms authorized to see them.
    Internal-only events NEVER reach customer:{id}:public rooms.
    """
    try:
        socketio.emit(event_name, payload, room="internal:all")
        if customer_id is not None:
            socketio.emit(event_name, payload, room=f"customer:{customer_id}:internal")
            if customer_safe:
                socketio.emit(event_name, payload, room=f"customer:{customer_id}:public")
    except Exception:
        pass


def notify_users_for_customer(
    customer_id,
    category,
    title,
    message,
    entity_type=None,
    entity_id=None,
    link_path=None,
    priority="Medium",
    is_customer_safe=True,
    exclude_user_id=None,
    specific_user_ids=None,
):
    """
    Creates persistent notifications and pushes them in real time to authorized users.
    Customer users never receive notifications where is_customer_safe is False.
    """
    users = User.query.filter_by(is_active=True).all()
    created = []
    for u in users:
        if exclude_user_id and u.id == exclude_user_id:
            continue
        if specific_user_ids is not None and u.id not in specific_user_ids:
            continue
        if u.portal_type == "customer":
            if not is_customer_safe:
                continue
            if customer_id is None or u.primary_customer_id != int(customer_id):
                continue
        elif u.portal_type == "internal":
            allowed = get_authorized_customer_ids(u)
            if allowed is not None and customer_id is not None and int(customer_id) not in allowed:
                continue

        notif = Notification(
            user_id=u.id,
            customer_id=customer_id,
            category=category,
            priority=priority,
            title=title,
            message=message,
            entity_type=entity_type,
            entity_id=entity_id,
            link_path=link_path,
            is_customer_safe=is_customer_safe,
            email_status="Queued",
        )
        db.session.add(notif)
        db.session.flush()
        created.append(notif)
        try:
            socketio.emit("notification_created", notif.to_dict(), room=f"user:{u.id}")
        except Exception:
            pass
    return created
