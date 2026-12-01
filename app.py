import os
import re
import csv
import io
import uuid
from datetime import datetime
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for, flash,
                   session, abort, send_from_directory, send_file, current_app)
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash
from werkzeug.utils import secure_filename
from mysql.connector import IntegrityError, Error

from config import Config
from db import get_db, close_db, query, execute, migrate_database
from auth import (verify_and_upgrade_password, load_logged_in_user,
                  login_required, current_user)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

def build_export(rows, headers, filename, export_format, sheet_name="Data"):
    """Create CSV, XLSX, or PDF downloads in memory."""
    export_format = (export_format or "csv").lower()
    output = io.BytesIO()

    if export_format == "csv":
        text_output = io.StringIO(newline="")
        writer = csv.writer(text_output)
        writer.writerow([label for _key, label in headers])
        for row in rows:
            writer.writerow([row.get(key) if row.get(key) is not None else ""
                             for key, _label in headers])
        output.write(text_output.getvalue().encode("utf-8-sig"))
        mimetype, extension = "text/csv; charset=utf-8", "csv"

    elif export_format == "xlsx":
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = sheet_name[:31]
        sheet.append([label for _key, label in headers])
        for row in rows:
            sheet.append([row.get(key) if row.get(key) is not None else ""
                          for key, _label in headers])
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="334C43")
            cell.alignment = Alignment(horizontal="center")
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for column in sheet.columns:
            letter = column[0].column_letter
            width = min(max(max(len(str(c.value or "")) for c in column) + 2, 12), 42)
            sheet.column_dimensions[letter].width = width
        workbook.save(output)
        mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        extension = "xlsx"

    elif export_format == "pdf":
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import landscape, A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.units import mm
        from xml.sax.saxutils import escape
        doc = SimpleDocTemplate(output, pagesize=landscape(A4),
                                rightMargin=14*mm, leftMargin=14*mm,
                                topMargin=14*mm, bottomMargin=14*mm)
        styles = getSampleStyleSheet()
        data = [[Paragraph("<b>" + escape(label) + "</b>", styles["BodyText"])
                 for _key, label in headers]]
        for row in rows:
            data.append([Paragraph(escape(str(row.get(key) or "—")), styles["BodyText"])
                         for key, _label in headers])
        table = Table(data, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334c43")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#d9e1dc")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, colors.HexColor("#f4f7f5")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        doc.build([Paragraph(escape(sheet_name), styles["Title"]),
                   Spacer(1, 5*mm), table])
        mimetype, extension = "application/pdf", "pdf"
    else:
        abort(400, description="Format export harus csv, xlsx, atau pdf.")

    output.seek(0)
    return send_file(output, mimetype=mimetype, as_attachment=True,
                     download_name="{}.{}".format(filename, extension))


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    CSRFProtect(app)
    app.teardown_appcontext(close_db)
    app.before_request(load_logged_in_user)

    with app.app_context():
        try:
            migrate_database()
        except Error as exc:
            raise RuntimeError(
                "Tidak dapat menyiapkan database. Pastikan MySQL XAMPP aktif "
                "dan konfigurasi .env benar. Detail: " + str(exc)
            ) from exc

    @app.context_processor
    def inject_user():
        return {"logged_user": current_user()}

    @app.route("/")
    def index():
        return redirect(url_for("dashboard") if session.get("user_id")
                        else url_for("login"))

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if session.get("user_id"):
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            confirm = request.form.get("confirm_password", "")
            if not re.fullmatch(r"[A-Za-z0-9_.-]{3,50}", username):
                flash("Username 3–50 karakter: huruf, angka, titik, _ atau -.", "danger")
            elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                flash("Format email tidak valid.", "danger")
            elif len(password) < 8:
                flash("Password minimal 8 karakter.", "danger")
            elif password != confirm:
                flash("Konfirmasi password tidak sama.", "danger")
            else:
                try:
                    execute(
                        "INSERT INTO users (username, email, password_hash) VALUES (%s,%s,%s)",
                        (username, email, generate_password_hash(password))
                    )
                    flash("Akun berhasil dibuat. Silakan login.", "success")
                    return redirect(url_for("login"))
                except IntegrityError:
                    flash("Username atau email sudah digunakan.", "danger")
                except Error:
                    current_app.logger.exception("Registration database error")
                    flash("Registrasi gagal karena masalah database.", "danger")
        return render_template("auth/register.html")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if session.get("user_id"):
            return redirect(url_for("dashboard"))
        if request.method == "POST":
            identity = request.form.get("identity", "").strip()
            password = request.form.get("password", "")
            user = query(
                "SELECT id, username, email, password_hash FROM users "
                "WHERE username=%s OR email=%s LIMIT 1",
                (identity, identity.lower()), one=True
            )
            if user and verify_and_upgrade_password(user, password):
                session.clear()
                session["user_id"] = user["id"]
                session.permanent = True
                flash("Selamat datang kembali, " + user["username"] + "!", "success")
                return redirect(url_for("dashboard"))
            flash("Username/email atau password salah.", "danger")
        return render_template("auth/login.html")

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout():
        session.clear()
        flash("Anda berhasil logout.", "success")
        return redirect(url_for("login"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        stats = {
            "users": query("SELECT COUNT(*) AS n FROM users", one=True)["n"],
            "personal": query("SELECT COUNT(*) AS n FROM personal_data", one=True)["n"],
        }
        recent = query(
            "SELECT id, name, gender, phone FROM personal_data ORDER BY id DESC LIMIT 6"
        )
        return render_template("dashboard.html", stats=stats, recent=recent)

    @app.route("/users", methods=["GET", "POST"])
    @login_required
    def users():
        if request.method == "POST":
            action = request.form.get("action")
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip().lower() or None
            password = request.form.get("password", "")
            user_id = request.form.get("user_id")
            try:
                if action == "add":
                    if not username or len(password) < 8:
                        flash("Username wajib diisi dan password minimal 8 karakter.", "danger")
                    else:
                        execute("INSERT INTO users (username,email,password_hash) VALUES (%s,%s,%s)",
                                (username, email, generate_password_hash(password)))
                        flash("User berhasil ditambahkan.", "success")
                elif action == "update" and user_id:
                    if not username:
                        flash("Username wajib diisi.", "danger")
                    elif password and len(password) < 8:
                        flash("Password baru minimal 8 karakter.", "danger")
                    elif password:
                        execute("UPDATE users SET username=%s,email=%s,password_hash=%s WHERE id=%s",
                                (username, email, generate_password_hash(password), user_id))
                        flash("Data user dan password berhasil diperbarui.", "success")
                    else:
                        execute("UPDATE users SET username=%s,email=%s WHERE id=%s",
                                (username, email, user_id))
                        flash("Data user berhasil diperbarui.", "success")
                elif action == "delete" and user_id:
                    if int(user_id) == session["user_id"]:
                        flash("Anda tidak dapat menghapus akun yang sedang digunakan.", "danger")
                    else:
                        execute("DELETE FROM users WHERE id=%s", (user_id,))
                        flash("User berhasil dihapus.", "success")
            except IntegrityError:
                flash("Username atau email sudah digunakan.", "danger")
            except Error:
                current_app.logger.exception("User CRUD error")
                flash("Operasi user gagal. Periksa koneksi database.", "danger")
            return redirect(url_for("users"))
        rows = query("SELECT id, username, email FROM users ORDER BY id DESC")
        return render_template("users.html", users=rows)


    @app.route("/users/export")
    @login_required
    def export_users():
        # Authentication hashes and secrets are intentionally excluded.
        rows = query("SELECT id, username, email FROM users ORDER BY id ASC")
        headers = [("id", "ID"), ("username", "Username"), ("email", "Email")]
        return build_export(rows, headers, "data-user",
                            request.args.get("format"), "Data User")

    @app.route("/profil-pribadi/export")
    @login_required
    def export_personal():
        # Export only personal records owned by the signed-in account.
        rows = query(
            "SELECT id,name,gender,address,birth_date,phone,photo "
            "FROM personal_data WHERE user_id=%s ORDER BY id ASC",
            (session["user_id"],)
        )
        headers = [("id", "ID"), ("name", "Nama"),
                   ("gender", "Jenis kelamin"), ("address", "Alamat"),
                   ("birth_date", "Tanggal lahir"),
                   ("phone", "Nomor telepon"), ("photo", "Nama file foto")]
        return build_export(rows, headers, "data-profil-pribadi",
                            request.args.get("format"), "Profil Pribadi")

    @app.route("/profil-pribadi", methods=["GET", "POST"])
    @login_required
    def profil_pribadi():
        if request.method == "POST":
            action = request.form.get("action")
            record_id = request.form.get("record_id")
            name = request.form.get("name", "").strip()
            gender = request.form.get("gender", "")
            address = request.form.get("address", "").strip()
            birth_date = request.form.get("birth_date", "").strip() or None
            phone = request.form.get("phone", "").strip()
            photo = request.form.get("existing_photo", "").strip() or None
            uploaded = request.files.get("photo_file")
            if uploaded and uploaded.filename:
                original = secure_filename(uploaded.filename)
                ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
                if ext not in ALLOWED_EXTENSIONS:
                    flash("Format foto harus PNG, JPG, JPEG, WEBP, atau GIF.", "danger")
                    return redirect(url_for("profil_pribadi"))
                photo = f"{uuid.uuid4().hex}.{ext}"
                uploaded.save(os.path.join(current_app.config["UPLOAD_FOLDER"], photo))
            if not name:
                flash("Nama wajib diisi.", "danger")
                return redirect(url_for("profil_pribadi"))
            if birth_date:
                try:
                    datetime.strptime(birth_date, "%Y-%m-%d")
                except ValueError:
                    flash("Tanggal lahir harus berformat YYYY-MM-DD.", "danger")
                    return redirect(url_for("profil_pribadi"))
            try:
                if action == "add":
                    execute("""INSERT INTO personal_data
                        (name,gender,address,birth_date,phone,photo,user_id)
                        VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                        (name, gender, address, birth_date, phone, photo, session["user_id"]))
                    flash("Data pribadi berhasil ditambahkan.", "success")
                elif action == "update" and record_id:
                    execute("""UPDATE personal_data SET name=%s,gender=%s,address=%s,
                        birth_date=%s,phone=%s,photo=%s WHERE id=%s""",
                        (name, gender, address, birth_date, phone, photo, record_id))
                    flash("Data pribadi berhasil diperbarui.", "success")
                return redirect(url_for("profil_pribadi"))
            except Error:
                current_app.logger.exception("Personal data save error")
                flash("Data gagal disimpan. Periksa database.", "danger")
                return redirect(url_for("profil_pribadi"))

        rows = query("""SELECT id,name,gender,address,birth_date,phone,photo,user_id
                        FROM personal_data ORDER BY id DESC""")
        # Use the latest record belonging to this account as the profile preview.
        own = query("""SELECT id,name,gender,address,birth_date,phone,photo,user_id
                       FROM personal_data WHERE user_id=%s ORDER BY id DESC LIMIT 1""",
                    (session["user_id"],), one=True)
        return render_template("profil_pribadi.html", records=rows, profile=own)

    @app.route("/profil-pribadi/<int:record_id>/delete", methods=["POST"])
    @login_required
    def delete_personal(record_id):
        execute("DELETE FROM personal_data WHERE id=%s", (record_id,))
        flash("Data pribadi berhasil dihapus.", "success")
        return redirect(url_for("profil_pribadi"))

    @app.route("/uploads/<path:filename>")
    @login_required
    def uploaded_file(filename):
        return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename)

    @app.route("/import-csv", methods=["POST"])
    @login_required
    def import_csv():
        file = request.files.get("csv_file")
        if not file or not file.filename.lower().endswith(".csv"):
            flash("Pilih file CSV terlebih dahulu.", "danger")
            return redirect(url_for("profil_pribadi"))
        try:
            stream = io.StringIO(file.stream.read().decode("utf-8-sig"))
            reader = csv.DictReader(stream)
            required = {"name", "gender", "address", "birth_date", "phone", "photo"}
            if not required.issubset(set(reader.fieldnames or [])):
                raise ValueError("Header CSV harus: name, gender, address, birth_date, phone, photo")
            count = 0
            for row in reader:
                birth = row.get("birth_date", "").strip() or None
                if birth:
                    datetime.strptime(birth, "%Y-%m-%d")
                execute("""INSERT INTO personal_data
                    (name,gender,address,birth_date,phone,photo,user_id)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (row["name"], row["gender"], row["address"], birth,
                     row["phone"], row["photo"], session["user_id"]))
                count += 1
            flash(f"Berhasil mengimpor {count} data.", "success")
        except (UnicodeDecodeError, ValueError, Error):
            current_app.logger.exception("CSV import failed")
            flash("Import CSV gagal. Periksa format dan isi file.", "danger")
        return redirect(url_for("profil_pribadi"))

    @app.errorhandler(413)
    def too_large(_error):
        flash("Ukuran file terlalu besar. Maksimal 5 MB.", "danger")
        return redirect(url_for("profil_pribadi"))

    @app.errorhandler(500)
    def server_error(_error):
        return render_template("error.html"), 500

    return app

app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
