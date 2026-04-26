# Library Management System
### SE-AI-DS Mini Project | SQLite + Flask + Python

---

## What's New in v2

- ✅ **Edit Books** — pencil button on each book opens an edit modal
- ✅ **Edit Members** — pencil button on each member opens an edit modal
- ✅ **Total Members** stat shown on dashboard
- ✅ **Total Copies** (sum of qty) shown under Books stat
- ✅ **Duplicate loan guard** — prevents issuing same book twice to same member
- ✅ **Genre filter** on books API (`/api/books?genre=Fiction`)
- ✅ **ISBN search** — search now matches ISBN as well
- ✅ **GET single book/member** endpoints (`/api/books/<id>`, `/api/members/<id>`)
- ✅ **Genre stats** in report (`/api/report` includes `genre_stats`)
- ✅ **Return error guard** — prevents double-returning a book

---

## Project Structure

```
library_management/
├── app.py               ← Flask backend (all routes + SQLite logic)
├── requirements.txt     ← Python dependencies
├── library.db           ← SQLite database (auto-created on first run)
├── README.md
└── templates/
    └── index.html       ← Frontend UI (HTML + CSS + JavaScript)
```

---

## Setup & Run

### Step 1 — Install Python 3.8+
```
python --version
```

### Step 2 — Open the project folder in VS Code
`File → Open Folder → select library_management/`

### Step 3 — Open the VS Code Terminal
`View → Terminal`  (or press Ctrl + `)

### Step 4 — Install Flask
```
pip install flask
```

### Step 5 — Run the app
```
python app.py
```

### Step 6 — Open in browser
Go to: **http://127.0.0.1:5000**

---

## Database Schema (SQLite)

```sql
CREATE TABLE books (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT NOT NULL,
    author     TEXT NOT NULL,
    isbn       TEXT,
    genre      TEXT,
    qty        INTEGER DEFAULT 1,
    available  INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (date('now'))
);

CREATE TABLE members (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    email      TEXT,
    phone      TEXT,
    join_date  TEXT,
    created_at TEXT DEFAULT (date('now'))
);

CREATE TABLE loans (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id     INTEGER NOT NULL,
    member_id   INTEGER NOT NULL,
    issue_date  TEXT NOT NULL,
    due_date    TEXT NOT NULL,
    return_date TEXT,
    status      TEXT DEFAULT 'active',
    FOREIGN KEY (book_id)   REFERENCES books(id),
    FOREIGN KEY (member_id) REFERENCES members(id)
);
```

---

## API Endpoints

| Method | URL                        | Description                    |
|--------|----------------------------|--------------------------------|
| GET    | /api/books                 | List/search books (+ genre filter) |
| POST   | /api/books                 | Add a book                     |
| GET    | /api/books/\<id\>          | Get single book                |
| PUT    | /api/books/\<id\>          | **Edit a book** (new)          |
| DELETE | /api/books/\<id\>          | Delete a book                  |
| GET    | /api/genres                | List all genres (new)          |
| GET    | /api/members               | List/search members            |
| POST   | /api/members               | Register a member              |
| GET    | /api/members/\<id\>        | Get single member              |
| PUT    | /api/members/\<id\>        | **Edit a member** (new)        |
| DELETE | /api/members/\<id\>        | Delete a member                |
| GET    | /api/loans                 | List loans (filterable)        |
| POST   | /api/loans                 | Issue a book                   |
| PUT    | /api/loans/\<id\>/return   | Return a book                  |
| GET    | /api/stats                 | Dashboard statistics           |
| GET    | /api/report                | Report analytics + genre stats |
| GET    | /api/available_books       | Available books for dropdown   |
| GET    | /api/members_list          | Lightweight members dropdown   |

---

## Features

- **Dashboard** — Live stats: total books, copies, available, active loans, overdue, members
- **Books** — Add, edit, search, delete books with genre tagging
- **Members** — Register, edit, search, delete members
- **Loans** — Issue books, return books, filter by status
- **Report** — Most borrowed books, top members, genre distribution, return rate
- Overdue detection (highlighted in red)
- Data persists in `library.db` (SQLite file)
