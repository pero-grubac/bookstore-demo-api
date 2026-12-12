<div align="center">

# 📚 Bookstore

**An online bookshop for public-domain classics: a React shop on a FastAPI API, where orders reserve stock under row locks and a Celery worker sends the confirmation e-mail.**

**[Open the live demo](https://bookstore-web-43ha.onrender.com/)** · **[API docs](https://bookstore-demo-api.onrender.com/docs)** · **[Code on request](https://pero-grubac.github.io/#contact)** · **[Case study](https://pero-grubac.github.io/projects/bookstore/)**

<img src="images/demo.gif" alt="Bookstore demo: a signed-in customer scrolls the catalog shelves, opens Great Expectations, adds two copies to the cart, places the order, sees the confirmation e-mail arrive from the worker and opens it in the inbox" width="900">

</div>

---

## 🌐 Live demo

| What | Where |
|------|-------|
| 🛒 **The bookshop** | **[bookstore-web-43ha.onrender.com](https://bookstore-web-43ha.onrender.com/)** |
| 📖 **API docs** (Swagger UI) | [bookstore-demo-api.onrender.com/docs](https://bookstore-demo-api.onrender.com/docs) |

| Role | Account | Password |
|------|---------|----------|
| 👤 Customer | `demo.customer1@example.com` … `demo.customer5@example.com` | `bookstore-demo` |
| 🔑 Admin | `demo.admin@example.com` | `bookstore-demo` |

- **No sign-up.** On the sign-in page, "Try as a customer" and "Try as an admin" sign in with one click. In Swagger UI, click **Authorize** and enter the e-mail as *username*.
- **The first load can take up to a minute.** The API runs on free hosting that sleeps after 15 minutes without visitors. The page says so while the API wakes up.
- **The data resets every 6 hours**, so orders and edits disappear. Demo accounts have small limits, and some actions are disabled; the page shows the reason next to the button.
- **No real e-mail is sent.** The worker records each message, and the shop's *My e-mails* page shows it.

---

## 📌 What it does

**Bookstore** is a live demo of a FastAPI backend with a React frontend. Customers browse the shelves by category, search the titles, put a few books in the cart and place the order. The API checks and reserves the stock in one transaction, answers straight away, and leaves the confirmation e-mail to a Celery worker. The page then waits for that e-mail and shows it as soon as the worker has recorded it.

The catalog has 37 public-domain books by 14 authors, world and Serbian classics, in 10 categories. The demo data also comes with 12 orders in every status and their e-mails.

| Part | Stack | What it does |
|------|-------|--------------|
| 🖥️ **Web** | React 19, TypeScript, Vite | The shop and the admin pages, a static site that calls the API from the browser |
| ⚙️ **API** | FastAPI, SQLAlchemy 2.1, Alembic | Catalog, JWT accounts, orders, the e-mail outbox, the demo's rules |
| 📨 **Worker** | Celery | Sends (in the demo: records) each order's confirmation e-mail |

---

## 🎬 The shop by role

Each recording shows the main flow of one role on a local run with demo data.

### 👤 Customer

<img src="images/customer.gif" alt="Customer: signs in with Try as a customer, filters the Serbian Literature shelf, opens Gospođa ministarka, adds it to the cart and places the order, cancels the pending order in My orders, then reads the confirmation e-mail in My e-mails" width="900">

Try as a customer → Serbian Literature shelf → open a book → add to cart → place the order → My orders → cancel the pending order → My e-mails → read the confirmation.

### 🔑 Admin

<img src="images/admin.gif" alt="Admin: signs in with Try as an admin, marks a pending order as paid and then as shipped using the status tabs, edits Pride and Prejudice where a stock of 5000 is refused with the demo limit and 250 is saved, then opens the customer list with masked e-mail addresses" width="900">

Try as an admin → Pending orders → mark as paid → mark as shipped → edit a book → stock 5000 refused with the demo limit → stock 250 saved → Customers, with e-mail addresses masked.

### 📱 Customer on a phone

<img src="images/phone.gif" alt="Customer on a phone: signs in, scrolls the shelves, opens Pride and Prejudice, adds it to the cart, places the order and opens the confirmation e-mail" width="390">

Try as a customer → scroll the shelves → open a book → add to cart → place the order → open the confirmation e-mail.

### 📖 The API in Swagger UI

<img src="images/swagger.gif" alt="Bookstore API: logging in through Swagger's Authorize dialog, listing books, placing an order for two books and getting 201, then opening the order confirmation e-mail in a local mail catcher" width="900">

Authorize → `GET /books` → `POST /orders` answers `201` → the worker's confirmation e-mail arrives a moment later.

---

## ✨ Features by role

**👤 Customer**
- Catalog shelves, one per category, with a title search as you type and filters by category and author, kept in the URL
- Book pages with the author, first publication, ISBN, stock and price
- A cart with the demo limits shown where they apply: up to 3 copies of a book and 5 books per order
- The confirmation e-mail appears on the page as soon as the worker has recorded it
- My orders with status tabs; a pending order can be cancelled, and its books go back to stock
- An inbox that opens each e-mail's HTML in a sandboxed frame

**🔑 Admin**
- Every customer's orders, filtered by status, moved from pending to paid to shipped, or cancelled
- Books, authors and categories: create, edit, delete
- The customers and every e-mail, with addresses masked for the demo admin

**🌐 Everyone**
- A wake screen while the free API host starts, and a How it works page that opens without the API
- Unavailable actions stay visible with the reason, and a refusal from the API shows the API's own reason
- From a 360 px phone to a wide desktop

Every rule is enforced by the API; the shop only explains what the API would refuse.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    B[Browser]
    WEB[Web<br/>React static site]

    subgraph APP["One container"]
        API[API<br/>FastAPI]
        W[Celery worker]
    end

    PG[(PostgreSQL<br/>catalog · customers · orders)]
    OUT[(E-mail outbox<br/>recorded e-mails)]
    R[(Redis<br/>book cache · task queue)]

    B -- "loads the site" --> WEB
    B -- "fetch + Bearer token (CORS)" --> API
    API --> PG
    API -- "cache · queue the e-mail task" --> R
    R -- "deliver the task" --> W
    W -- "read the order" --> PG
    W -- "record the e-mail" --> OUT
    API -- "GET /emails" --> OUT
```

- **The server decides prices and stock.** The client sends only book ids and quantities. The book rows stay locked while the order is placed (`SELECT … FOR UPDATE`), so two visitors can't buy the last copy twice.
- **The e-mail never slows down or breaks an order.** The task is queued only after the commit. If the queue is down, the order is still placed and only the e-mail is skipped.
- **The cache is best-effort.** A single book is served from Redis and cleared when the book or its stock changes. If Redis fails, the API keeps working from PostgreSQL.
- **One folder per feature.** Authors, books, categories, customers, orders and e-mails each have the same four files: models, schemas, service and router. Services raise domain errors, and one handler turns them into `404` or `409`.
- **Typed against the real API.** The web app's types are generated from the API's OpenAPI schema, so a call to an endpoint that doesn't exist fails the type check.
- **A public demo with its own rules.** Registration is off, text is checked for links and contact details, orders have caps per account, per IP and in total, and sign-ins and writes are rate-limited. A scheduled workflow resets the data every 6 hours in one transaction.

---

## 🛠️ Tech stack

- **API:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.1, Alembic, PyJWT and Argon2 (OAuth2 password flow), Swagger UI
- **Worker:** Celery 5 with Redis as the broker
- **Web:** React 19, React Router, TypeScript 6, Vite 8, plain CSS, bundled fonts
- **Data:** PostgreSQL 17, Redis 7
- **Running it:** Docker Compose locally, GitHub Actions, free hosting for the live demo

---

## 🧪 Tests

Counted in December 2026:

- **API:** 371 tests with pytest and httpx, including a role matrix of 231 that calls every endpoint as an anonymous visitor, a demo customer, a demo admin, a customer, an admin, a forged token and an expired token, and checks the reason of every `403`
- **Web:** 75 tests with Vitest and Testing Library, 37 of them checking the WCAG AA contrast of every colour

CI also resets the demo data twice on PostgreSQL and Redis, and runs a smoke test of the whole Docker stack: migrations, seed, sign-in, an order, and its e-mail arriving through the worker.

---

## 📬 Code on request

The source code is in private repositories. To see it, ask through the **[contact form on my portfolio](https://pero-grubac.github.io/#contact)**.

More about how it was built: the **[Bookstore case study](https://pero-grubac.github.io/projects/bookstore/)**.
