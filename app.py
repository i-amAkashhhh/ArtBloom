from flask import (
    Flask, jsonify, request, render_template,
    redirect, url_for, session, g, abort
)
import sqlite3
import os
import secrets
import hmac
import io
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename

# =====================================
# 1. APP SETTINGS
# =====================================
app = Flask(__name__)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Keep existing database and environment variable names for compatibility.
DB_NAME = os.path.join(BASE_DIR, "artbloom.db")
UPLOAD_FOLDER = os.path.join(app.static_folder, "images")
VIDEO_FOLDER = os.path.join(app.static_folder, "videos")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(VIDEO_FOLDER, exist_ok=True)
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
app.config["MAX_CONTENT_LENGTH"] = 35 * 1024 * 1024  # Max total request; videos up to 30 MB
app.secret_key = os.environ.get("ARTBLOOM_SECRET_KEY") or secrets.token_hex(32)
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "0") == "1",
)
SITE_NAME = "Nidhi Creative art classes"

# =====================================
# 2. DATABASE HELPERS
# =====================================
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_NAME)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(error):
    db = g.pop("db", None)
    if db is not None:
        db.close()

def setup_database():
    db = sqlite3.connect(DB_NAME)
    try:
        db.execute("""
            CREATE TABLE IF NOT EXISTS courses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                level TEXT NOT NULL,
                description TEXT DEFAULT '',
                age_group TEXT DEFAULT '',
                duration TEXT DEFAULT '',
                fees TEXT DEFAULT '',
                image TEXT DEFAULT ''
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS achievements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                achievement_date TEXT NOT NULL DEFAULT '',
                image TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        # Safely upgrade existing databases without deleting any saved achievements.
        columns = {row[1] for row in db.execute("PRAGMA table_info(achievements)")}
        if "video" not in columns:
            db.execute("ALTER TABLE achievements ADD COLUMN video TEXT NOT NULL DEFAULT ''")
        db.execute("""
            CREATE TABLE IF NOT EXISTS site_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL DEFAULT ''
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS gallery (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                image TEXT NOT NULL DEFAULT '',
                video TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        defaults = {
            'tagline': 'A Creative Space for Young Artists',
            'hero_heading': 'Where Little Artists Shine!',
            'hero_description': 'Welcome to Nidhi Creative art classes! Discover the joy of drawing, painting, colours and creativity. We help young artists explore their imagination and develop artistic skills.',
            'about_heading': 'About Nidhi Creative art classes',
            'about_text': 'Nidhi Creative art classes is a creative learning space where children explore their imagination through drawing, painting and traditional Indian art. Our goal is to encourage creativity, build artistic confidence and help every student develop their unique drawing and painting skills.',
            'gallery_heading': 'Our Art Gallery',
            'gallery_description': 'Explore beautiful drawings, paintings and creative artworks from Nidhi Creative art classes.',
            'achievements_heading': 'Our Achievements',
            'achievements_description': 'Celebrating the awards, certificates and achievements of our talented young artists.',
            'contact_heading': 'Join Nidhi Creative art classes!',
            'contact_description': 'Interested in our drawing classes? Contact us to learn more about available courses, class timings, fees and admission details.',
            'contact_email': '', 'contact_phone': '', 'contact_address': '',
            'contact_button': 'Contact for Admission',
            'home_profile_image': '',
        }
        db.executemany('INSERT OR IGNORE INTO site_settings (key, value) VALUES (?, ?)', defaults.items())
        # Seed the original artwork gallery only on first introduction of this feature.
        migration_key = 'gallery_initialized'
        already = db.execute('SELECT 1 FROM site_settings WHERE key=?', (migration_key,)).fetchone()
        if not already:
            for title, filename in [('Student Painting 1', 'painting1.png'), ('Traditional Art', 'cg_art.jpg'), ('Student Painting 2', 'painting2.png')]:
                db.execute('INSERT INTO gallery (title, image) VALUES (?, ?)', (title, filename))
            db.execute('INSERT INTO site_settings (key, value) VALUES (?, ?)', (migration_key, '1'))
        count = db.execute("SELECT COUNT(*) FROM courses").fetchone()[0]
        if count == 0:
            db.executemany(
                "INSERT INTO courses (name, level) VALUES (?, ?)",
                [
                    ("Basic Drawing", "Beginner"),
                    ("Watercolor Painting", "Intermediate"),
                    ("Pencil Sketching", "Beginner"),
                    ("PachWai Art", "Beginner"),
                    ("Chhatisgarhi Art", "Beginner"),
                ],
            )
        db.commit()
    finally:
        db.close()

def all_courses():
    rows = get_db().execute("SELECT * FROM courses ORDER BY id").fetchall()
    return [dict(row) for row in rows]

def get_site_settings():
    rows = get_db().execute('SELECT key, value FROM site_settings').fetchall()
    return {row['key']: row['value'] for row in rows}

def all_gallery():
    rows = get_db().execute('SELECT * FROM gallery ORDER BY id DESC').fetchall()
    return [dict(row) for row in rows]

def all_achievements():
    rows = get_db().execute(
        "SELECT * FROM achievements ORDER BY created_at DESC, id DESC"
    ).fetchall()
    return [dict(row) for row in rows]

# =====================================
# 3. PUBLIC PAGES AND READ-ONLY APIs
# =====================================
@app.route("/")
def website_home():
    return render_template(
        "index.html", courses=all_courses(),
        achievements=all_achievements(), gallery=all_gallery(), settings=get_site_settings(), site_name=SITE_NAME,
    )

@app.route("/api/home", methods=["GET"])
def home():
    return jsonify({
        "project": SITE_NAME,
        "message": "Welcome to Nidhi Creative art classes!",
        "status": "success",
    })

@app.route("/api/courses", methods=["GET"])
def get_courses():
    return jsonify(all_courses())

@app.route("/api/achievements", methods=["GET"])
def get_achievements():
    return jsonify(all_achievements())

# Existing public course write routes stay forbidden.
@app.route("/api/courses", methods=["POST"])
def add_course():
    abort(403)

@app.route("/api/courses/<int:id>", methods=["PUT"])
def update_course(id):
    abort(403)

@app.route("/api/courses/<int:id>", methods=["DELETE"])
def delete_course(id):
    abort(403)

# =====================================
# 4. ADMIN AUTHENTICATION AND CSRF
# =====================================
def admin_logged_in():
    return session.get("admin") is True

def check_csrf():
    submitted = request.form.get("csrf", "")
    expected = session.get("csrf", "")
    if not expected or not hmac.compare_digest(submitted, expected):
        abort(403)

def require_admin():
    if not admin_logged_in():
        abort(403)
    check_csrf()

@app.route("/admin")
def admin():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(32)
    if not admin_logged_in():
        return render_template("admin.html", logged_in=False, site_name=SITE_NAME)
    return render_template(
        "admin.html", logged_in=True, courses=all_courses(),
        achievements=all_achievements(), gallery=all_gallery(), settings=get_site_settings(), site_name=SITE_NAME,
    )

@app.route("/admin/login", methods=["POST"])
def admin_login():
    check_csrf()
    password = request.form.get("password", "")
    correct_password = os.environ.get("7959@Akash", "7959@Akash")
    if correct_password and hmac.compare_digest(password, correct_password):
        session.clear()
        session["admin"] = True
        session["csrf"] = secrets.token_hex(32)
        return redirect(url_for("admin"))
    return "Incorrect admin password", 401

# =====================================
# 5. SAFE IMAGE UPLOAD / CLEANUP
# =====================================
def upload_image(image_file):
    if not image_file or not image_file.filename:
        return None
    original_name = secure_filename(image_file.filename)
    if "." not in original_name:
        raise ValueError("Image extension missing")
    extension = original_name.rsplit(".", 1)[-1].lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Only JPG, PNG and WEBP images are allowed")
    image_bytes = image_file.read()
    if not image_bytes:
        raise ValueError("Image is empty")
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            image_format = img.format
            img.verify()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise ValueError("Invalid image file")
    formats = {"JPEG": {"jpg", "jpeg"}, "PNG": {"png"}, "WEBP": {"webp"}}
    if image_format not in formats or extension not in formats[image_format]:
        raise ValueError("Image extension does not match its format")
    filename = secrets.token_hex(16) + "." + extension
    destination = os.path.join(UPLOAD_FOLDER, filename)
    with open(destination, "wb") as output:
        output.write(image_bytes)
    return filename

def upload_video(file):
    """Store a limited-size MP4 or WebM file with a generated filename."""
    if not file or not file.filename:
        return None
    original = secure_filename(file.filename)
    ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
    if ext not in {"mp4", "webm"}:
        raise ValueError("Only MP4 or WEBM videos are allowed")
    # Check basic container signatures, not only the extension.
    header = file.stream.read(12)
    file.stream.seek(0)
    if ext == "mp4" and header[4:8] != b"ftyp":
        raise ValueError("Invalid MP4 video")
    if ext == "webm" and not header.startswith(b"\x1a\x45\xdf\xa3"):
        raise ValueError("Invalid WEBM video")
    filename = secrets.token_hex(16) + "." + ext
    path = Path(VIDEO_FOLDER) / filename
    size = 0
    try:
        with path.open("wb") as out:
            while True:
                chunk = file.stream.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > 30 * 1024 * 1024:
                    raise ValueError("Video must be smaller than 30 MB")
                out.write(chunk)
        if not size:
            raise ValueError("Video is empty")
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return filename


def delete_unused_video(filename):
    if not filename or Path(filename).name != filename:
        return
    db = get_db()
    count = db.execute("SELECT COUNT(*) FROM achievements WHERE video=?", (filename,)).fetchone()[0]
    gallery_count = db.execute("SELECT COUNT(*) FROM gallery WHERE video=?", (filename,)).fetchone()[0]
    if not count and not gallery_count:
        (Path(VIDEO_FOLDER) / filename).unlink(missing_ok=True)


def delete_unused_image(filename):
    """Remove uploads only if no course or achievement still references them."""
    if not filename or os.path.basename(filename) != filename:
        return
    db = get_db()
    course_refs = db.execute("SELECT COUNT(*) FROM courses WHERE image=?", (filename,)).fetchone()[0]
    achievement_refs = db.execute("SELECT COUNT(*) FROM achievements WHERE image=?", (filename,)).fetchone()[0]
    gallery_refs = db.execute("SELECT COUNT(*) FROM gallery WHERE image=?", (filename,)).fetchone()[0]
    profile_ref = db.execute("SELECT COUNT(*) FROM site_settings WHERE key='home_profile_image' AND value=?", (filename,)).fetchone()[0]
    if course_refs or achievement_refs or gallery_refs or profile_ref:
        return
    # Only remove randomly named uploads, never original gallery assets.
    stem = Path(filename).stem
    if len(stem) != 32 or any(ch not in '0123456789abcdef' for ch in stem):
        return
    image_path = Path(UPLOAD_FOLDER) / filename
    if image_path.is_file():
        image_path.unlink()

# =====================================
# 6. COURSE MANAGEMENT (EXISTING ROUTES)
# =====================================
@app.route("/admin/save", methods=["POST"])
def save_course():
    require_admin()
    course_id = request.form.get("id", "").strip()
    name = request.form.get("name", "").strip()
    level = request.form.get("level", "").strip()
    description = request.form.get("description", "").strip()
    age_group = request.form.get("age_group", "").strip()
    duration = request.form.get("duration", "").strip()
    fees = request.form.get("fees", "").strip()
    if not name or not level:
        return "Course name and level required", 400
    db = get_db()
    old_image = ""
    if course_id:
        old = db.execute("SELECT * FROM courses WHERE id=?", (course_id,)).fetchone()
        if old is None:
            return "Course not found", 404
        old_image = old["image"] or ""
    image = old_image
    image_file = request.files.get("image")
    if image_file and image_file.filename:
        try:
            image = upload_image(image_file)
        except ValueError as error:
            return str(error), 400
    values = (name, level, description, age_group, duration, fees, image)
    try:
        if course_id:
            db.execute("""
                UPDATE courses SET name=?, level=?, description=?,
                    age_group=?, duration=?, fees=?, image=? WHERE id=?
            """, values + (course_id,))
        else:
            db.execute("""
                INSERT INTO courses (name, level, description, age_group, duration, fees, image)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, values)
        db.commit()
    except Exception:
        db.rollback()
        if image != old_image:
            delete_unused_image(image)
        raise
    if image != old_image:
        delete_unused_image(old_image)
    return redirect(url_for("admin"))

@app.route("/admin/delete/<int:id>", methods=["POST"])
def admin_delete(id):
    require_admin()
    db = get_db()
    old = db.execute("SELECT image FROM courses WHERE id=?", (id,)).fetchone()
    if old is None:
        return "Course not found", 404
    db.execute("DELETE FROM courses WHERE id=?", (id,))
    db.commit()
    delete_unused_image(old["image"])
    return redirect(url_for("admin"))

# =====================================
# 7. ACHIEVEMENT MANAGEMENT (NEW)
# =====================================
@app.route("/admin/achievements/save", methods=["POST"])
def save_achievement():
    require_admin()
    achievement_id = request.form.get("id", "").strip()
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    achievement_date = request.form.get("achievement_date", "").strip()
    if not title or len(title) > 200:
        return "Achievement title is required (max 200 characters)", 400
    if len(description) > 3000 or len(achievement_date) > 50:
        return "Achievement details are too long", 400
    db = get_db()
    old_image = old_video = ""
    if achievement_id:
        old = db.execute("SELECT * FROM achievements WHERE id=?", (achievement_id,)).fetchone()
        if old is None:
            return "Achievement not found", 404
        old_image = old["image"] or ""
        old_video = old["video"] or ""
    image, video = old_image, old_video
    image_file = request.files.get("image")
    video_file = request.files.get("video")
    try:
        if image_file and image_file.filename:
            image = upload_image(image_file)
        if video_file and video_file.filename:
            video = upload_video(video_file)
    except ValueError as error:
        if image != old_image:
            delete_unused_image(image)
        if video != old_video:
            delete_unused_video(video)
        return str(error), 400
    if request.form.get("remove_image") == "1":
        if image and image != old_image:
            delete_unused_image(image)
        image = ""
    if request.form.get("remove_video") == "1":
        if video and video != old_video:
            delete_unused_video(video)
        video = ""
    if not image and not video:
        if image != old_image:
            delete_unused_image(image)
        if video != old_video:
            delete_unused_video(video)
        return "Upload at least one photo or video", 400
    try:
        if achievement_id:
            db.execute("""
                UPDATE achievements SET title=?, description=?, achievement_date=?, image=?, video=?
                WHERE id=?
            """, (title, description, achievement_date, image, video, achievement_id))
        else:
            db.execute("""
                INSERT INTO achievements (title, description, achievement_date, image, video)
                VALUES (?, ?, ?, ?, ?)
            """, (title, description, achievement_date, image, video))
        db.commit()
    except Exception:
        db.rollback()
        if image != old_image:
            delete_unused_image(image)
        if video != old_video:
            delete_unused_video(video)
        raise
    if image != old_image:
        delete_unused_image(old_image)
    if video != old_video:
        delete_unused_video(old_video)
    return redirect(url_for("admin", _anchor="achievements-admin"))


@app.route("/admin/achievements/delete/<int:id>", methods=["POST"])
def delete_achievement(id):
    require_admin()
    db = get_db()
    old = db.execute("SELECT image, video FROM achievements WHERE id=?", (id,)).fetchone()
    if old is None:
        return "Achievement not found", 404
    db.execute("DELETE FROM achievements WHERE id=?", (id,))
    db.commit()
    delete_unused_image(old["image"])
    delete_unused_video(old["video"])
    return redirect(url_for("admin", _anchor="achievements-admin"))

# =====================================
# 8. HOMEPAGE TEXT AND CONTACT SETTINGS
# =====================================
EDITABLE_FIELDS = (
    'tagline', 'hero_heading', 'hero_description',
    'about_heading', 'about_text',
    'gallery_heading', 'gallery_description',
    'achievements_heading', 'achievements_description',
    'contact_heading', 'contact_description',
    'contact_email', 'contact_phone', 'contact_address', 'contact_button',
)

@app.route('/admin/settings/save', methods=['POST'])
def save_site_settings():
    require_admin()
    db = get_db()
    for key in EDITABLE_FIELDS:
        value = request.form.get(key, '').strip()
        if len(value) > 4000:
            return 'Text is too long: ' + key, 400
        if key == 'contact_email' and value and ('@' not in value or '\n' in value or '\r' in value):
            return 'Enter a valid contact email', 400
        if key == 'contact_phone' and any(c not in '+-() 0123456789' for c in value):
            return 'Invalid phone number', 400
        db.execute('UPDATE site_settings SET value=? WHERE key=?', (value, key))
    db.commit()
    return redirect(url_for('admin', _anchor='site-settings'))

# =====================================
# 9. ART GALLERY MANAGEMENT
# =====================================
@app.route('/admin/gallery/save', methods=['POST'])
def save_gallery_item():
    require_admin()
    item_id = request.form.get('id', '').strip()
    title = request.form.get('title', '').strip()
    description = request.form.get('description', '').strip()
    if len(title) > 200 or len(description) > 3000:
        return 'Gallery title/description too long', 400
    db = get_db()
    old_image = old_video = ''
    if item_id:
        old = db.execute('SELECT * FROM gallery WHERE id=?', (item_id,)).fetchone()
        if old is None:
            return 'Gallery item not found', 404
        old_image, old_video = old['image'] or '', old['video'] or ''
    image, video = old_image, old_video
    try:
        photo_file, video_file = request.files.get('image'), request.files.get('video')
        if photo_file and photo_file.filename:
            image = upload_image(photo_file)
        if video_file and video_file.filename:
            video = upload_video(video_file)
    except ValueError as e:
        if image != old_image: delete_unused_image(image)
        if video != old_video: delete_unused_video(video)
        return str(e), 400
    if request.form.get('remove_image') == '1':
        if image != old_image: delete_unused_image(image)
        image = ''
    if request.form.get('remove_video') == '1':
        if video != old_video: delete_unused_video(video)
        video = ''
    if not image and not video:
        if image != old_image: delete_unused_image(image)
        if video != old_video: delete_unused_video(video)
        return 'Gallery item needs a photo or video', 400
    try:
        if item_id:
            db.execute('UPDATE gallery SET title=?, description=?, image=?, video=? WHERE id=?',
                       (title, description, image, video, item_id))
        else:
            db.execute('INSERT INTO gallery (title, description, image, video) VALUES (?, ?, ?, ?)',
                       (title, description, image, video))
        db.commit()
    except Exception:
        db.rollback()
        if image != old_image: delete_unused_image(image)
        if video != old_video: delete_unused_video(video)
        raise
    if image != old_image: delete_unused_image(old_image)
    if video != old_video: delete_unused_video(old_video)
    return redirect(url_for('admin', _anchor='gallery-admin'))

@app.route('/admin/gallery/delete/<int:id>', methods=['POST'])
def delete_gallery_item(id):
    require_admin()
    db = get_db()
    old = db.execute('SELECT image, video FROM gallery WHERE id=?', (id,)).fetchone()
    if old is None:
        return 'Gallery item not found', 404
    db.execute('DELETE FROM gallery WHERE id=?', (id,))
    db.commit()
    delete_unused_image(old['image'])
    delete_unused_video(old['video'])
    return redirect(url_for('admin', _anchor='gallery-admin'))


# =====================================
# HOME PROFILE PHOTO (ADMIN ONLY)
# =====================================
@app.route('/admin/profile-photo/save', methods=['POST'])
def save_home_profile_photo():
    require_admin()
    db = get_db()
    old = db.execute("SELECT value FROM site_settings WHERE key='home_profile_image'").fetchone()
    old_filename = old['value'] if old else ''
    remove = request.form.get('remove_profile_photo') == '1'
    incoming = request.files.get('profile_photo')
    if remove and incoming and incoming.filename:
        return 'Choose either remove or upload a new photo', 400
    new_filename = old_filename
    if incoming and incoming.filename:
        try:
            new_filename = upload_image(incoming)
        except ValueError as exc:
            return str(exc), 400
    elif remove:
        new_filename = ''
    db.execute("INSERT INTO site_settings (key, value) VALUES ('home_profile_image', ?) "
               "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (new_filename,))
    db.commit()
    if old_filename and old_filename != new_filename:
        delete_unused_image(old_filename)
    return redirect(url_for('admin', _anchor='profile-photo-admin'))

# =====================================
# 8. LOGOUT AND START
# =====================================
@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    require_admin()
    session.clear()
    return redirect(url_for("admin"))

if __name__ == "__main__":
    setup_database()
    app.run(debug=False)
