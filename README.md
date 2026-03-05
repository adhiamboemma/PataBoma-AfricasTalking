# 🏠 PataBoma

> **"We took the TO LET signs off the gates and put them into a USSD menu."**

PataBoma connects people in Nairobi's informal rental market to affordable housing via **USSD** (search) and **SMS** (connect) — requiring **zero data and zero internet**.

---

## ⚡ Quick Start (Get Live in 60 Minutes)

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env with your Africa's Talking credentials
```

### 3. Run migrations & load demo data

```bash
python manage.py migrate
python manage.py setup_demo
# Creates admin/admin superuser + 5 sample listings
```

### 4. Start the server

```bash
python manage.py runserver
```

### 5. Expose via Ngrok

```bash
ngrok http 8000
# Copy the https URL, e.g. https://abc123.ngrok-free.app
```

Add the ngrok host to `.env`:

```
ALLOWED_HOSTS=localhost,127.0.0.1,abc123.ngrok-free.app
```

---

## 📱 Africa's Talking Setup

### USSD Service Code

1. Log in to [Africa's Talking](https://account.africastalking.com/)
2. Go to **USSD → Service Codes**
3. Your code is: `*789*5961#`
4. Set the **callback URL** to: `https://YOUR-NGROK-ID.ngrok-free.app/ussd/`
   - Example: `https://abc123.ngrok-free.app/ussd/`
   - The `/ussd/` path at the end is **required**
5. Save

> **Callback URL = `https://<ngrok-subdomain>.ngrok-free.app/ussd/`**

### Fix AT Username

Your API key (`atsk_6f7bc8f75...`) is a **production key**, not a sandbox key.
Update `.env` with your actual AT account username:

```
AT_USERNAME=your_actual_at_username   # e.g. "pataboma" or your email prefix
AT_API_KEY=atsk_6f7bc8f75175ece2b46eda538313ee67ec2e58a4b2748ff441ec06dee4f126ce442b5152
```

Find your username at: https://account.africastalking.com/ (shown top-right after login)

### Test the flow

Dial `*789*5961#` in the AT Simulator:

```
Welcome to PataBoma!
Find affordable houses near you.
1. Search for a House
2. About PataBoma
0. Exit
```

Select `1` → Choose area → Choose house type → Select listing → **SMS sent!**

---

## 🗂️ Project Structure

```
PataBoma/
├── manage.py
├── requirements.txt
├── .env                          # Your secrets (not committed)
├── .env.example                  # Template
├── pataboma/
│   ├── settings.py               # Django settings + AT credentials
│   └── urls.py                   # URL routing
└── listings/
    ├── models.py                 # House model
    ├── views.py                  # USSD callback + SMS logic
    ├── admin.py                  # Django Admin config
    ├── fixtures/
    │   └── sample_houses.json    # Demo data (5 listings)
    └── management/commands/
        └── setup_demo.py         # One-command demo setup
```

---

## 🔑 Environment Variables

| Variable            | Description                   | Default               |
| ------------------- | ----------------------------- | --------------------- |
| `DJANGO_SECRET_KEY` | Django secret key             | insecure dev key      |
| `DJANGO_DEBUG`      | Debug mode                    | `True`                |
| `ALLOWED_HOSTS`     | Comma-separated allowed hosts | `localhost,127.0.0.1` |
| `AT_USERNAME`       | Africa's Talking username     | `sandbox`             |
| `AT_API_KEY`        | Africa's Talking API key      | _(your key)_          |

---

## 📲 USSD Session Flow

```
*789*5961#
    │
    ▼
[Main Menu]
    │
    ├─ 1. Search for a House
    │       │
    │       ▼
    │   [Area Menu]  (Roysambu / Kasarani / Zimmerman …)
    │       │
    │       ▼
    │   [Type Menu]  (Bedsitter / 1BR / 2BR …)
    │       │
    │       ▼
    │   [Listings]   (up to 5, sorted by price)
    │       │
    │       ▼
    │   [Select]  → SMS to seeker + SMS to landlord
    │
    └─ 2. About PataBoma
```

---

## 🏆 The Pitch

> _"Existing apps are for the elite. PataBoma is for the person walking through Roysambu right now. We took the 'TO LET' signs off the gates and put them into a USSD menu. We didn't just build a list; we built a bridge to the landlord via SMS, requiring zero data and zero internet."_

---

## 🛠️ Admin Panel

Visit `http://127.0.0.1:8000/admin/` → login with `admin` / `admin`

Add houses via the **House Listings** section. Mark `is_available = False` when a house is taken.

---

## 📦 Tech Stack

- **Django** – web framework
- **Africa's Talking** – USSD gateway + SMS delivery
- **SQLite** – database (swap for PostgreSQL in production)
- **Ngrok** – local tunnel for AT callbacks during development
