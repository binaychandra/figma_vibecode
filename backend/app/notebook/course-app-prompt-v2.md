# Course Platform — Full-Stack PRD (v2)

Build a course-listing web app: **React frontend** (`frontend/`) driven by **Figma designs** + **FastAPI backend** (`backend/`) + pre-seeded **SQLite DB**.

---

## A. PROJECT STRUCTURE

```
project-root/
├── frontend/              ← React 18 + Vite 5 (port 5173)
│   ├── index.html
│   ├── package.json       ← EXISTS (add react-router-dom)
│   ├── vite.config.js     ← MODIFY proxy to backend
│   └── src/
│       ├── main.jsx       ← MODIFY (wrap in BrowserRouter)
│       ├── App.jsx        ← REPLACE (routing shell)
│       ├── App.css        ← REPLACE (all styles)
│       ├── pages/         ← NEW — one file per Figma page
│       └── components/    ← NEW — reusable components from Figma
│
├── backend/               ← FastAPI + sqlite3 (port 8000)
│   ├── main.py            ← NEW (FastAPI app, routes, CORS)
│   ├── db.py              ← NEW (DB access layer)
│   ├── models.py          ← NEW (Pydantic response schemas)
│   └── requirements.txt   ← NEW
│
└── db/
    └── courses.db         ← PRE-SEEDED (20 rows), do NOT modify
```

---

## B. DATABASE (read-only)

File: `db/courses.db` — 20 rows (10 Tech, 10 Business). **Do NOT recreate or modify.**

```sql
CREATE TABLE courses (
  id                INTEGER PRIMARY KEY AUTOINCREMENT,
  slug              TEXT NOT NULL UNIQUE,
  title             TEXT NOT NULL,
  short_description TEXT,
  full_description  TEXT,
  instructor_name   TEXT,
  price_inr         INTEGER NOT NULL,
  rating            REAL DEFAULT 0,
  thumbnail_url     TEXT,
  hero_media_url    TEXT,
  category          TEXT,            -- "Tech" | "Business"
  course_outcomes   TEXT,            -- JSON string: '["a","b","c","d"]'
  is_featured       INTEGER DEFAULT 0,
  created_at        TEXT DEFAULT (datetime('now'))
);
```

`course_outcomes` parse rule (backend-side before returning):
- Starts with `[` → `json.loads()` | Else → split by `\n`, strip | `None` → `[]`

---

## C. BACKEND — FastAPI (exact specification)

### C.1 Setup

```
# backend/requirements.txt
fastapi>=0.110
uvicorn[standard]>=0.29
```

```bash
cd backend && pip install -r requirements.txt && uvicorn main:app --reload --port 8000
```

DB path: `../db/courses.db` (relative from `backend/`).

### C.2 CORS (`main.py`)

```python
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
```

### C.3 Pydantic Models (`models.py`)

**CourseSummary** (list/card fields):
`id, slug, title, short_description, instructor_name, price_inr, rating, thumbnail_url, category, is_featured`

**CourseDetail** (all fields):
`id, slug, title, short_description, full_description, instructor_name, price_inr, rating, thumbnail_url, hero_media_url, category, course_outcomes: list[str], is_featured, created_at`

**PagedResponse**: `{ "page": int, "page_size": int, "total": int, "items": list[CourseSummary] }`

### C.4 Endpoints

| Method | Route                         | Params                                                 | Response       |
|--------|-------------------------------|--------------------------------------------------------|----------------|
| GET    | `/api/v1/health`              | —                                                      | `{"status":"ok"}` |
| GET    | `/api/v1/courses`             | `?category=` `?featured=1` `?page=1` `?page_size=20`  | PagedResponse  |
| GET    | `/api/v1/courses/{course_id}` | path: `course_id` (int)                                | CourseDetail   |

**`/api/v1/courses` filter logic:**
- No params → all courses (paged, default page=1, page_size=20)
- `?featured=1` → only `is_featured = 1`
- `?category=Tech` → case-insensitive match
- Filters combine: `?category=Tech&featured=1`
- `page_size` max 100

**`/api/v1/courses/{course_id}` errors:**
- Not found → 404: `{"error":{"code":"COURSE_NOT_FOUND","message":"No course found for id 99"}}`

### C.5 DB Layer (`db.py`)

- `sqlite3` stdlib only, no ORM
- `row_factory = sqlite3.Row`
- Build WHERE dynamically with parameterized `?` — **never** f-strings in SQL
- List query: summary columns only. Detail query: `SELECT *`, parse `course_outcomes`

### C.6 Response examples

**List item (CourseSummary):**
```json
{"id":1,"slug":"python-basics","title":"Python Basics","short_description":"Learn Python","instructor_name":"John","price_inr":499,"rating":4.5,"thumbnail_url":"...","category":"Tech","is_featured":1}
```

**Detail (CourseDetail):**
```json
{"id":1,"slug":"python-basics","title":"Python Basics","short_description":"Learn Python","full_description":"Complete course...","instructor_name":"John","price_inr":499,"rating":4.5,"thumbnail_url":"...","hero_media_url":"...","category":"Tech","course_outcomes":["Outcome 1","Outcome 2","Outcome 3","Outcome 4"],"is_featured":1,"created_at":"2026-04-10 09:30:00"}
```

---

## D. FRONTEND — React (Figma-driven)

### D.1 Design Source

**The frontend UI must be built by faithfully translating the provided Figma designs.** The Figma file contains four page designs:

1. **HomePage** — hero section, popular courses grid with category filters, course cards
2. **CourseListPage** — hero banner, search bar, vertical list of course rows
3. **CourseDetailPage** — two-column layout with media, course info, pricing panel, and learning outcomes
4. **AboutPage** — static page presenting platform/company information (mission, team, values, etc.) as laid out in the Figma design

**Instructions:**
- Match the Figma layout, spacing, typography, colors, and component hierarchy exactly
- Extract reusable components (Navbar, Footer, CourseCard, etc.) from repeated Figma patterns
- Use responsive breakpoints where the Figma shows desktop/mobile variants
- Where Figma uses placeholder images, render grey placeholder `<div>`s with matching aspect ratios

### D.2 Setup

Existing: React 18 + Vite 5 on port 5173.

```bash
cd frontend && npm install react-router-dom
```

### D.3 Vite Proxy (`vite.config.js`)

```js
proxy: { '/api': 'http://localhost:8000' }
```

Remove any old proxy entries.

### D.4 Routing

Wrap `<App />` in `<BrowserRouter>`. App renders a shared layout (Navbar + page content + Footer).

| Path              | Page                | Data source                               |
|-------------------|---------------------|-------------------------------------------|
| `/`               | HomePage            | `GET /api/v1/courses?featured=1`          |
| `/courses`        | CourseListPage      | `GET /api/v1/courses`                     |
| `/courses/:id`    | CourseDetailPage    | `GET /api/v1/courses/{id}`                |
| `/about`          | AboutPage           | *(none — static Figma content)*           |

All navigation via React Router `<Link>` / `useNavigate()` — **no full-page reloads**.

### D.5 Data ↔ UI Mapping

The frontend consumes the backend API. Here is how each Figma page maps to API calls:

| Figma page element                  | API call                                           | Fields used                                       |
|-------------------------------------|----------------------------------------------------|----------------------------------------------------|
| HomePage: Featured cards on mount   | `GET /api/v1/courses?featured=1`                   | id, title, short_description, price_inr, rating, thumbnail_url |
| HomePage: Category "Tech" chip      | `GET /api/v1/courses?category=Tech&featured=1`     | same as above                                      |
| HomePage: Category "Business" chip  | `GET /api/v1/courses?category=Business&featured=1` | same as above                                      |
| HomePage: Category "All" chip       | `GET /api/v1/courses?featured=1`                   | same as above                                      |
| HomePage: Card click                | Navigate to `/courses/{id}`                        | id from item                                       |
| CourseList: All courses on mount    | `GET /api/v1/courses`                              | id, title, short_description, price_inr, rating, thumbnail_url |
| CourseList: Search (client-side)    | Filter already-fetched list by `title` (`includes`) | title                                             |
| CourseList: Course row click        | Navigate to `/courses/{id}`                        | id from item                                       |
| CourseDetail: Page load             | `GET /api/v1/courses/{id}` via `useParams()`       | All CourseDetail fields                            |
| CourseDetail: Learning outcomes     | `course_outcomes` from API (already a `list[str]`)  | course_outcomes                                   |

### D.6 Click Event → API Call Map

Every interactive element on each page and the exact API call it triggers:

#### HomePage (`/`)

| # | User action                              | Trigger           | API call                                            | Then                              |
|---|------------------------------------------|--------------------|-----------------------------------------------------|-----------------------------------|
| 1 | Page loads                               | `useEffect` mount  | `GET /api/v1/courses?featured=1`                    | Populate card grid                |
| 2 | Click **"Courses"** in Navbar            | `<Link>` click     | *(none — navigates to `/courses`)*                  | CourseListPage handles its own fetch |
| 3 | Click **"About"** in Navbar              | `<Link>` click     | *(none — navigates to `/about`)*                    | AboutPage renders static content  |
| 4 | Click **"All"** category chip            | `onClick`          | `GET /api/v1/courses?featured=1`                    | Replace card grid with results    |
| 5 | Click **"Tech"** category chip           | `onClick`          | `GET /api/v1/courses?category=Tech&featured=1`      | Replace card grid with results    |
| 6 | Click **"Business"** category chip       | `onClick`          | `GET /api/v1/courses?category=Business&featured=1`  | Replace card grid with results    |
| 7 | Click **"Explore Courses"** CTA button   | `<Link>` click     | *(none — navigates to `/courses`)*                  | CourseListPage loads              |
| 8 | Click any **CourseCard**                 | `<Link>` click     | *(none — navigates to `/courses/{id}`)*             | CourseDetailPage handles fetch    |

#### CourseListPage (`/courses`)

| # | User action                              | Trigger           | API call                                            | Then                              |
|---|------------------------------------------|--------------------|-----------------------------------------------------|-----------------------------------|
| 1 | Page loads                               | `useEffect` mount  | `GET /api/v1/courses`                               | Populate full course list         |
| 2 | Type in search box + click **Search** / Enter | `onClick` / `onKeyDown` | *(none — client-side filter on `title`)*     | Filter displayed list by `includes` match |
| 3 | Clear search / empty input               | `onClick` / `onChange` | *(none — reset to full fetched list)*           | Show all courses again            |
| 4 | Click any **course row**                 | `<Link>` click     | *(none — navigates to `/courses/{id}`)*             | CourseDetailPage handles fetch    |
| 5 | Click **"About"** in Navbar              | `<Link>` click     | *(none — navigates to `/about`)*                    | AboutPage renders static content  |

#### CourseDetailPage (`/courses/:id`)

| # | User action                              | Trigger           | API call                                            | Then                              |
|---|------------------------------------------|--------------------|-----------------------------------------------------|-----------------------------------|
| 1 | Page loads                               | `useEffect` mount  | `GET /api/v1/courses/{id}` (id from `useParams()`)  | Populate all detail fields        |
| 2 | Click **"Home"** in Navbar               | `<Link>` click     | *(none — navigates to `/`)*                         | HomePage handles its own fetch    |
| 3 | Click **"Courses"** in Navbar            | `<Link>` click     | *(none — navigates to `/courses`)*                  | CourseListPage handles its own fetch |
| 4 | Click **"About"** in Navbar              | `<Link>` click     | *(none — navigates to `/about`)*                    | AboutPage renders static content  |
| 5 | ENROLL NOW / ADD TO CART / Wishlist / Share | —               | *(none — visual placeholders only)*                 | No action                         |

#### AboutPage (`/about`)

| # | User action                              | Trigger           | API call                                            | Then                              |
|---|------------------------------------------|--------------------|-----------------------------------------------------|-----------------------------------|
| 1 | Page loads                               | *(none)*           | *(none — fully static)*                             | Render Figma About page content   |
| 2 | Click **"Home"** in Navbar               | `<Link>` click     | *(none — navigates to `/`)*                         | HomePage handles its own fetch    |
| 3 | Click **"Courses"** in Navbar            | `<Link>` click     | *(none — navigates to `/courses`)*                  | CourseListPage handles its own fetch |

> **Key point:** Only 3 unique API calls exist — `courses?featured=1`, `courses` (all), and `courses/{id}`. Category filtering uses query params on the same `/api/v1/courses` endpoint. Navigation between pages is purely React Router — no API call until the destination page mounts. The AboutPage is fully static — it makes no API calls and renders directly from Figma design content.

### D.7 Frontend behavior rules

- Show "Loading..." while any fetch is in progress
- Show user-friendly error message if a fetch fails
- CourseDetailPage: if API returns 404, show "Course not found"
- Price: always display with `₹` prefix, no decimals (e.g., `₹499`)
- Ratings: render filled ★ / empty ☆ (max 5), based on `rating` value
- `course_outcomes` arrives as a ready `list[str]` from the API — no frontend parsing needed
- Buttons like ENROLL NOW, ADD TO CART, Wishlist, Share in Figma are **visual only** — no backend action

---

## E. CONNECTIVITY & VERIFICATION

### Startup

```bash
# Terminal 1 — Backend
cd backend && pip install -r requirements.txt && uvicorn main:app --reload --port 8000

# Terminal 2 — Frontend
cd frontend && npm install && npm run dev
```

### Checklist

| # | What                   | How                                                      | Expected                                   |
|---|------------------------|----------------------------------------------------------|--------------------------------------------|
| 1 | Backend health         | `curl http://localhost:8000/api/v1/health`               | `{"status":"ok"}`                          |
| 2 | All courses            | `curl http://localhost:8000/api/v1/courses`              | JSON with `page`, `total`, `items[]`       |
| 3 | Featured filter        | `curl ".../courses?featured=1"`                          | Only `is_featured=1` items                 |
| 4 | Category filter        | `curl ".../courses?category=Tech"`                       | Only Tech items                            |
| 5 | Detail by id           | `curl .../courses/1`                                     | Full detail, `course_outcomes` as list     |
| 6 | 404 handling           | `curl .../courses/999`                                   | 404 with error JSON                        |
| 7 | Frontend renders       | Open `http://localhost:5173`                             | HomePage with featured courses             |
| 8 | Proxy works            | Browser DevTools → Network                               | `/api/v1/*` proxied to 8000               |
| 9 | Category chips         | Click Tech / Business / All                              | Cards update                               |
| 10| Card navigation        | Click any card                                           | Detail page loads with correct data        |
| 11| Course list            | Click "Courses" in navbar                                | All 20 courses shown                       |
| 12| Search                 | Type in search box                                       | List filters by title                      |
| 13| Outcomes grid          | View any course detail                                   | 4 outcomes with ✓ in 2-col layout          |
| 14| About page             | Click "About" in Navbar from any page                    | AboutPage renders with Figma design content |
| 15| Swagger docs           | Open `http://localhost:8000/docs`                        | FastAPI auto-docs render                   |

---

## F. RULES

1. **Do NOT modify `db/courses.db`** — pre-seeded, read-only
2. **Parameterized SQL only** — `cursor.execute(sql, (param,))`, never f-strings
3. **React Router only** — no `window.location`, no `<a href>`
4. **Backend parses `course_outcomes`** → frontend gets `list[str]` directly
5. **Price** — `₹` prefix, no decimals
6. **Loading + error states** — every page
7. **Backend** → `backend/` folder, Python only. Ignore existing `server.js`/`package.json` there
8. **Frontend** → `frontend/src/`. Replace old todo content
9. **CORS** — backend allows `http://localhost:5173`
10. **No extra features** — no auth, cart, wishlist logic, payments, or admin CRUD
11. **Figma fidelity** — frontend must match provided Figma designs for layout, spacing, and visual hierarchy
