import os
import uuid
from pathlib import Path
from flask import current_app
from werkzeug.utils import secure_filename


def allowed_file(filename):
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


def save_uploaded_file(file_storage):
    original_name = secure_filename(file_storage.filename or "document.txt")
    if not original_name:
        original_name = "document.txt"
    if not allowed_file(original_name):
        raise ValueError(f"File type not permitted: {original_name}")

    os.makedirs(current_app.config["ATTACHMENTS_DIR"], exist_ok=True)
    ext = original_name.rsplit(".", 1)[1].lower() if "." in original_name else "bin"
    stored_name = f"{uuid.uuid4().hex}.{ext}"
    dest = Path(current_app.config["ATTACHMENTS_DIR"]) / stored_name
    file_storage.save(str(dest))
    size = dest.stat().st_size
    return original_name, stored_name, size


def get_attachment_path(stored_filename):
    # Prevent path traversal
    safe = os.path.basename(stored_filename)
    return Path(current_app.config["ATTACHMENTS_DIR"]) / safe


def write_synthetic_file(filename, content_text):
    os.makedirs(current_app.config["ATTACHMENTS_DIR"], exist_ok=True)
    safe = secure_filename(filename) or "doc.txt"
    ext = safe.rsplit(".", 1)[1].lower() if "." in safe else "txt"
    stored_name = f"{uuid.uuid4().hex}.{ext}"
    dest = Path(current_app.config["ATTACHMENTS_DIR"]) / stored_name
    data = content_text.encode("utf-8")
    dest.write_bytes(data)
    return safe, stored_name, len(data)
