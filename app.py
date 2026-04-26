from flask import Flask, render_template, request, jsonify, g
import sqlite3
import os
from datetime import datetime, timedelta

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), "library.db")


# ── Database helpers ────────────────────────────────────────────────────────────

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(error):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            title     TEXT NOT NULL,
            author    TEXT NOT NULL,
            isbn      TEXT,
            genre     TEXT,
            qty       INTEGER DEFAULT 1,
            available INTEGER DEFAULT 1,
            created_at TEXT DEFAULT (date('now'))
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS members (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT NOT NULL,
            email     TEXT,
            phone     TEXT,
            join_date TEXT,
            created_at TEXT DEFAULT (date('now'))
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS loans (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id     INTEGER NOT NULL,
            member_id   INTEGER NOT NULL,
            issue_date  TEXT NOT NULL,
            due_date    TEXT NOT NULL,
            return_date TEXT,
            status      TEXT DEFAULT 'active',
            FOREIGN KEY (book_id)   REFERENCES books(id),
            FOREIGN KEY (member_id) REFERENCES members(id)
        )
    """)

    # Seed sample data only if tables are empty
    if c.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
        today   = datetime.today().strftime("%Y-%m-%d")
        due14   = (datetime.today() + timedelta(days=14)).strftime("%Y-%m-%d")
        past3   = (datetime.today() - timedelta(days=3)).strftime("%Y-%m-%d")
        issued5 = (datetime.today() - timedelta(days=5)).strftime("%Y-%m-%d")

        books = [
            ("The Alchemist",              "Paulo Coelho",        "978-0062315007", "Fiction",     4),
            ("Clean Code",                 "Robert C. Martin",    "978-0132350884", "Technology",  3),
            ("Sapiens",                    "Yuval Noah Harari",   "978-0062316097", "History",     2),
            ("Atomic Habits",              "James Clear",         "978-0735211292", "Non-Fiction", 5),
            ("Introduction to Algorithms", "Cormen et al.",       "978-0262033848", "Technology",  2),
            ("Wings of Fire",              "A.P.J. Abdul Kalam",  "978-8173711466", "Biography",   3),
        ]
        for b in books:
            c.execute(
                "INSERT INTO books(title,author,isbn,genre,qty,available) VALUES(?,?,?,?,?,?)",
                (*b, b[4])
            )

        members = [
            ("Amit Sharma",  "amit@college.edu",  "9876543210"),
            ("Priya Patel",  "priya@college.edu", "9876543211"),
            ("Rahul Verma",  "rahul@college.edu", "9876543212"),
            ("Sneha Joshi",  "sneha@college.edu", "9876543213"),
        ]
        for m in members:
            c.execute(
                "INSERT INTO members(name,email,phone,join_date) VALUES(?,?,?,?)",
                (*m, today)
            )

        # Active loan
        c.execute(
            "INSERT INTO loans(book_id,member_id,issue_date,due_date,status) VALUES(1,1,?,?,'active')",
            (today, due14)
        )
        c.execute("UPDATE books SET available=available-1 WHERE id=1")

        # Overdue loan
        c.execute(
            "INSERT INTO loans(book_id,member_id,issue_date,due_date,status) VALUES(3,2,?,?,'active')",
            (issued5, past3)
        )
        c.execute("UPDATE books SET available=available-1 WHERE id=3")

    conn.commit()


# ── Pages ───────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


# ── Books API ───────────────────────────────────────────────────────────────────

@app.route("/api/books", methods=["GET"])
def get_books():
    search = request.args.get("search", "").strip()
    genre  = request.args.get("genre", "").strip()
    conn   = get_db()
    query  = "SELECT * FROM books"
    params = []

    conditions = []
    if search:
        conditions.append("(title LIKE ? OR author LIKE ? OR isbn LIKE ?)")
        params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
    if genre:
        conditions.append("genre = ?")
        params.append(genre)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY title"

    rows = conn.execute(query, params).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/books", methods=["POST"])
def add_book():
    d = request.json or {}
    title  = (d.get("title") or "").strip()
    author = (d.get("author") or "").strip()
    if not title or not author:
        return jsonify({"error": "Title and author are required"}), 400
    qty = max(1, int(d.get("qty", 1)))
    conn = get_db()
    conn.execute(
        "INSERT INTO books(title,author,isbn,genre,qty,available) VALUES(?,?,?,?,?,?)",
        (title, author, d.get("isbn", ""), d.get("genre", ""), qty, qty)
    )
    conn.commit()
    return jsonify({"message": "Book added successfully"})


@app.route("/api/books/<int:book_id>", methods=["GET"])
def get_book(book_id):
    conn = get_db()
    row  = conn.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
    if not row:
        return jsonify({"error": "Book not found"}), 404
    return jsonify(dict(row))


@app.route("/api/books/<int:book_id>", methods=["PUT"])
def update_book(book_id):
    d = request.json or {}
    title  = (d.get("title") or "").strip()
    author = (d.get("author") or "").strip()
    if not title or not author:
        return jsonify({"error": "Title and author are required"}), 400

    conn = get_db()
    book = conn.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
    if not book:
        return jsonify({"error": "Book not found"}), 404

    new_qty = max(1, int(d.get("qty", book["qty"])))
    # Adjust available proportionally if qty changed
    qty_diff = new_qty - book["qty"]
    new_avail = max(0, book["available"] + qty_diff)

    conn.execute(
        "UPDATE books SET title=?, author=?, isbn=?, genre=?, qty=?, available=? WHERE id=?",
        (title, author, d.get("isbn", book["isbn"]), d.get("genre", book["genre"]),
         new_qty, new_avail, book_id)
    )
    conn.commit()
    return jsonify({"message": "Book updated successfully"})


@app.route("/api/books/<int:book_id>", methods=["DELETE"])
def delete_book(book_id):
    conn   = get_db()
    active = conn.execute(
        "SELECT COUNT(*) FROM loans WHERE book_id=? AND status='active'", (book_id,)
    ).fetchone()[0]
    if active > 0:
        return jsonify({"error": "Book has active loans — cannot delete"}), 400
    conn.execute("DELETE FROM books WHERE id=?", (book_id,))
    conn.commit()
    return jsonify({"message": "Book removed"})


@app.route("/api/genres", methods=["GET"])
def get_genres():
    conn = get_db()
    rows = conn.execute(
        "SELECT DISTINCT genre FROM books WHERE genre IS NOT NULL AND genre != '' ORDER BY genre"
    ).fetchall()
    return jsonify([r["genre"] for r in rows])


# ── Members API ─────────────────────────────────────────────────────────────────

@app.route("/api/members", methods=["GET"])
def get_members():
    search = request.args.get("search", "").strip()
    conn   = get_db()
    base   = """SELECT m.*,
                    (SELECT COUNT(*) FROM loans WHERE member_id=m.id AND status='active') AS active_loans,
                    (SELECT COUNT(*) FROM loans WHERE member_id=m.id) AS total_loans
               FROM members m"""
    if search:
        rows = conn.execute(
            base + " WHERE m.name LIKE ? OR m.email LIKE ? OR m.phone LIKE ? ORDER BY m.name",
            (f"%{search}%", f"%{search}%", f"%{search}%")
        ).fetchall()
    else:
        rows = conn.execute(base + " ORDER BY m.name").fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/members", methods=["POST"])
def add_member():
    d    = request.json or {}
    name = (d.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Name is required"}), 400
    today = datetime.today().strftime("%Y-%m-%d")
    conn  = get_db()
    conn.execute(
        "INSERT INTO members(name,email,phone,join_date) VALUES(?,?,?,?)",
        (name, d.get("email", ""), d.get("phone", ""), today)
    )
    conn.commit()
    return jsonify({"message": "Member registered successfully"})


@app.route("/api/members/<int:member_id>", methods=["GET"])
def get_member(member_id):
    conn = get_db()
    row  = conn.execute("SELECT * FROM members WHERE id=?", (member_id,)).fetchone()
    if not row:
        return jsonify({"error": "Member not found"}), 404
    return jsonify(dict(row))


@app.route("/api/members/<int:member_id>", methods=["PUT"])
def update_member(member_id):
    d    = request.json or {}
    name = (d.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Name is required"}), 400
    conn   = get_db()
    member = conn.execute("SELECT * FROM members WHERE id=?", (member_id,)).fetchone()
    if not member:
        return jsonify({"error": "Member not found"}), 404
    conn.execute(
        "UPDATE members SET name=?, email=?, phone=? WHERE id=?",
        (name, d.get("email", member["email"]), d.get("phone", member["phone"]), member_id)
    )
    conn.commit()
    return jsonify({"message": "Member updated successfully"})


@app.route("/api/members/<int:member_id>", methods=["DELETE"])
def delete_member(member_id):
    conn   = get_db()
    active = conn.execute(
        "SELECT COUNT(*) FROM loans WHERE member_id=? AND status='active'", (member_id,)
    ).fetchone()[0]
    if active > 0:
        return jsonify({"error": "Member has active loans — cannot delete"}), 400
    conn.execute("DELETE FROM members WHERE id=?", (member_id,))
    conn.commit()
    return jsonify({"message": "Member removed"})


# ── Loans API ───────────────────────────────────────────────────────────────────

@app.route("/api/loans", methods=["GET"])
def get_loans():
    status_filter = request.args.get("filter", "all")
    today = datetime.today().strftime("%Y-%m-%d")
    conn  = get_db()

    base = """
        SELECT l.*, b.title AS book_title, m.name AS member_name
        FROM loans l
        JOIN books b ON l.book_id = b.id
        JOIN members m ON l.member_id = m.id
    """
    if status_filter == "active":
        rows = conn.execute(base + " WHERE l.status='active' AND l.due_date>=? ORDER BY l.due_date", (today,)).fetchall()
    elif status_filter == "overdue":
        rows = conn.execute(base + " WHERE l.status='active' AND l.due_date<? ORDER BY l.due_date", (today,)).fetchall()
    elif status_filter == "returned":
        rows = conn.execute(base + " WHERE l.status='returned' ORDER BY l.return_date DESC").fetchall()
    else:
        rows = conn.execute(base + " ORDER BY l.issue_date DESC").fetchall()

    return jsonify([dict(r) for r in rows])


@app.route("/api/loans", methods=["POST"])
def issue_book():
    d = request.json or {}
    if not d.get("book_id") or not d.get("member_id") or not d.get("due_date"):
        return jsonify({"error": "All fields are required"}), 400
    today = datetime.today().strftime("%Y-%m-%d")
    conn  = get_db()
    avail = conn.execute("SELECT available FROM books WHERE id=?", (d["book_id"],)).fetchone()
    if not avail or avail[0] < 1:
        return jsonify({"error": "Book is not available"}), 400
    # Check if member already has this book on loan
    already = conn.execute(
        "SELECT COUNT(*) FROM loans WHERE book_id=? AND member_id=? AND status='active'",
        (d["book_id"], d["member_id"])
    ).fetchone()[0]
    if already > 0:
        return jsonify({"error": "Member already has this book on loan"}), 400
    conn.execute(
        "INSERT INTO loans(book_id,member_id,issue_date,due_date,status) VALUES(?,?,?,?,'active')",
        (d["book_id"], d["member_id"], today, d["due_date"])
    )
    conn.execute("UPDATE books SET available=available-1 WHERE id=?", (d["book_id"],))
    conn.commit()
    return jsonify({"message": "Book issued successfully"})


@app.route("/api/loans/<int:loan_id>/return", methods=["PUT"])
def return_book(loan_id):
    today = datetime.today().strftime("%Y-%m-%d")
    conn  = get_db()
    loan  = conn.execute("SELECT * FROM loans WHERE id=?", (loan_id,)).fetchone()
    if not loan:
        return jsonify({"error": "Loan not found"}), 404
    if loan["status"] == "returned":
        return jsonify({"error": "Book already returned"}), 400
    conn.execute(
        "UPDATE loans SET status='returned', return_date=? WHERE id=?",
        (today, loan_id)
    )
    conn.execute("UPDATE books SET available=available+1 WHERE id=?", (loan["book_id"],))
    conn.commit()
    return jsonify({"message": "Book returned successfully"})


# ── Stats / Report API ──────────────────────────────────────────────────────────

@app.route("/api/stats")
def get_stats():
    today = datetime.today().strftime("%Y-%m-%d")
    conn  = get_db()
    total_books    = conn.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    total_copies   = conn.execute("SELECT SUM(qty) FROM books").fetchone()[0] or 0
    avail_books    = conn.execute("SELECT SUM(available) FROM books").fetchone()[0] or 0
    total_members  = conn.execute("SELECT COUNT(*) FROM members").fetchone()[0]
    active_loans   = conn.execute("SELECT COUNT(*) FROM loans WHERE status='active'").fetchone()[0]
    overdue_loans  = conn.execute(
        "SELECT COUNT(*) FROM loans WHERE status='active' AND due_date<?", (today,)
    ).fetchone()[0]
    returned       = conn.execute("SELECT COUNT(*) FROM loans WHERE status='returned'").fetchone()[0]
    return jsonify({
        "total_books":   total_books,
        "total_copies":  total_copies,
        "avail_books":   avail_books,
        "total_members": total_members,
        "active_loans":  active_loans,
        "overdue_loans": overdue_loans,
        "returned":      returned,
    })


@app.route("/api/report")
def get_report():
    conn = get_db()
    popular = conn.execute(
        """SELECT b.title, b.author, COUNT(l.id) n FROM loans l
           JOIN books b ON l.book_id=b.id
           GROUP BY b.id ORDER BY n DESC LIMIT 5"""
    ).fetchall()
    top_members = conn.execute(
        """SELECT m.name, COUNT(l.id) n FROM loans l
           JOIN members m ON l.member_id=m.id
           GROUP BY m.id ORDER BY n DESC LIMIT 5"""
    ).fetchall()
    genre_stats = conn.execute(
        """SELECT genre, COUNT(*) n FROM books
           WHERE genre IS NOT NULL AND genre != ''
           GROUP BY genre ORDER BY n DESC"""
    ).fetchall()
    return jsonify({
        "popular_books": [dict(r) for r in popular],
        "top_members":   [dict(r) for r in top_members],
        "genre_stats":   [dict(r) for r in genre_stats],
    })


@app.route("/api/available_books")
def available_books():
    conn = get_db()
    rows = conn.execute(
        "SELECT id, title, author FROM books WHERE available>0 ORDER BY title"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/members_list")
def members_list():
    """Lightweight member list for dropdowns."""
    conn = get_db()
    rows = conn.execute("SELECT id, name FROM members ORDER BY name").fetchall()
    return jsonify([dict(r) for r in rows])


# ── Run ─────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    with app.app_context():
        init_db()
    print("\n  📚 Library Management System")
    print("  Running at: http://127.0.0.1:5000\n")
    app.run(debug=True)
