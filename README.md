# UAS App — Modern Flask + XAMPP MySQL

This project modernizes the earlier Tkinter app as a responsive Flask web application while retaining the existing `users` and `personal_data` tables and CRUD workflows.

## 1. Before you start
- Back up `uas_app` in phpMyAdmin: select database → Export → Quick → SQL.
- Start MySQL in XAMPP.
- Python 3.10+ is recommended.

## 2. Configure
1. Copy `.env.example` to `.env`.
2. Set your MySQL credentials. Typical XAMPP defaults:
   - `DB_HOST=127.0.0.1`
   - `DB_PORT=3306`
   - `DB_USER=root`
   - `DB_PASSWORD=` (empty only if your local MySQL root account has no password)
   - `DB_NAME=uas_app`
3. Set `SECRET_KEY` to a long random value.

## 3. Install and run
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

python -m pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000

## 4. Register / login
Use **Buat akun** to create the first account. Login accepts username or email. There is no hard-coded default admin account.

### Legacy login compatibility
The previous Tkinter app stored SHA-256 password digests. On successful login, this app detects that legacy digest and upgrades it to a Werkzeug PBKDF2 password hash. New registrations and password changes use Werkzeug password hashing. Plain-text passwords are never stored.

## 5. Database migration
At startup, the app creates the original tables only if missing, then applies additive changes:
- `users.email VARCHAR(120) NULL` plus a unique index (multiple NULL values are allowed by MySQL).
- `personal_data.user_id INT NULL`.

Existing columns and records are retained. No existing personal records are assigned to a new account automatically, and no foreign key is added because legacy rows may not have an owner. Existing `photo` values are retained.

The `user_id` column marks records created from the new app. The profile photo panel displays the latest personal-data record created by the current account; the table keeps the previous CRUD records visible for compatibility.

## 6. Profile photos
Uploaded files are saved under `static/uploads/`. The database stores the generated filename in `personal_data.photo`. Supported formats: PNG, JPG, JPEG, WEBP, GIF. Maximum upload size: 5 MB.

## 7. CSV import
CSV must contain these headers:
```csv
name,gender,address,birth_date,phone,photo
```
Dates use `YYYY-MM-DD`; leave blank if unknown. Imported rows are tagged with the currently logged-in account ID.

## 8. Security / deployment notes
- Forms use CSRF protection.
- SQL uses parameterized queries.
- Session cookies are HttpOnly and SameSite=Lax.
- Use HTTPS and set `SESSION_COOKIE_SECURE=True` before public deployment.
- Do not use Flask debug mode on a public server.
- This is a local/classroom application; add role-based permissions before multi-user production deployment.
