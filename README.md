# Railway Management System

A Flask and MySQL web application for railway ticketing in Bangladesh. The app includes passenger registration and login, train search, ticket booking and cancellation, ticket history, an admin dashboard, and an optional Gemini-powered assistant that can respond in Bangla or English.

## Features

- Search trains and view schedules
- Book and cancel tickets
- View a passenger's ticket history
- Manage announcements and view admin reports
- Ask the optional AI assistant questions in Bangla or English
- Store railway data in MySQL

## Requirements

- Python 3.10 or later
- MySQL Server
- A Gemini API key to enable the AI assistant (optional)

## Run locally

1. Create and activate a virtual environment.

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install dependencies.

   ```powershell
   py -m pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set your local values. Keep `.env` private. Set `FLASK_SECRET_KEY` to a long random value, and set `GEMINI_API_KEY` if you want to use the assistant.

   ```powershell
   py app.py
   ```

   The app loads values from `.env`. The database helper creates the database and tables when the application starts. MySQL must be running and the configured user must have permission to create the database. If `GEMINI_API_KEY` is unset, the rest of the application can run without the AI assistant.

5. Open `http://127.0.0.1:5000` in your browser.

## Project structure

```text
app.py                  Flask routes and application logic
db.py                   MySQL connection and table setup
schema.sql              Standalone SQL schema
templates/              Jinja HTML pages
static/css/style.css    Application styles
docs/                   Entity relationship diagram
```

## Database diagram

![Railway management database entity relationship diagram](docs/railway-er-diagram.png)

## Notes

- The Gemini assistant is optional and requires a valid key in `GEMINI_API_KEY`.
- Keep API keys, passwords, and personal data out of commits.
- This repository contains the app source and schema. Local report and database seed files are excluded because they contain personal or sample records.
