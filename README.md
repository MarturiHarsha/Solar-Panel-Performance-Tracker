# Solar Panel Performance Tracker

A Software Engineering Project-Based Learning prototype for monitoring photovoltaic panel performance, energy generation, battery charge, threshold alerts, and maintenance activities.

## Features implemented

- Role-based login for **User**, **Technician**, and **Admin**
- Solar panel listing with ownership checks for normal users
- Telemetry ingestion for voltage, current, temperature, energy generated/consumed, and battery charge
- Automatic power and estimated conversion-efficiency calculation
- Configurable minimum/maximum thresholds and alert creation
- Alert listing and technician/admin alert resolution
- Maintenance scheduling and status updates
- CSV performance report export
- Dashboard with recent power readings and operational summaries
- SQLite database created automatically on first run

## Technology stack

Python, Flask, SQLite, HTML, CSS, Bootstrap 5, and Chart.js.

## Run locally (Windows)

1. Install Python 3.10 or newer.
2. Extract this project folder.
3. Open Command Prompt in the extracted folder.
4. Create a virtual environment:

   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

5. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

6. Start the application:

   ```bash
   python app.py
   ```

7. Open `http://127.0.0.1:5000` in your browser.

The database and demo records are created automatically.

## Demo login accounts

| Role | Email | Password |
|---|---|---|
| User | user@solar.test | User@123 |
| Technician | technician@solar.test | Tech@123 |
| Admin | admin@solar.test | Admin@123 |

These are demonstration credentials only. Change/remove them and configure a strong `SECRET_KEY` before any real deployment. Do not use real personal information in this demo.

## API documentation

See [`docs/API_DOCUMENTATION.md`](docs/API_DOCUMENTATION.md) for endpoints and example requests.

## Send sample telemetry

With the application running and logged in through the browser, the demo simulator can send sample readings. Open a second terminal and run:

```bash
pip install requests
python scripts/send_sample_telemetry.py
```

The simulator uses the demo User login and panel ID 1. Update the values in the script if your panel ID differs.

## Important implementation scope

This repository contains a working **software prototype** with sample telemetry. It does not directly connect to physical solar panels by itself. Real hardware integration requires an ESP32/Arduino or IoT gateway with voltage, current, and temperature sensors, configured to send authenticated telemetry to `POST /api/telemetry`.

The project report describes PDF reporting and a relational MySQL/PostgreSQL deployment option. This starter implementation exports CSV and uses SQLite to make local setup simple. These can be extended to PDFKit/ReportLab and MySQL/PostgreSQL for a production deployment.

## Suggested GitHub contents

- `app.py`
- `templates/`
- `static/`
- `scripts/`
- `docs/API_DOCUMENTATION.md`
- `requirements.txt`
- `README.md`
