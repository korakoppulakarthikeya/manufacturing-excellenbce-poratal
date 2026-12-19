from app import create_app
from app.extensions import socketio, db

app = create_app()

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        from app.models import User
        if User.query.count() == 0:
            from seed import seed_database
            seed_database()
    socketio.run(app, host="0.0.0.0", port=5001, debug=False, allow_unsafe_werkzeug=True)
