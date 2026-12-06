# Solar Panel Performance Tracker – REST API Documentation

Base URL for local development: `http://127.0.0.1:5000`

The current prototype uses Flask session authentication. Log in through `/login` in a browser before calling protected API endpoints from the same browser session. JSON endpoints return an error with HTTP 401 when no session exists.

## Health check

`GET /health`

Example response:

```json
{"status":"ok","service":"Solar Panel Performance Tracker API"}
```

## Authentication

`POST /login` – browser form login using email and password. The session cookie is then used for protected endpoints.

Demo credentials:
- User: `user@solar.test` / `User@123`
- Technician: `technician@solar.test` / `Tech@123`
- Admin: `admin@solar.test` / `Admin@123`

## Endpoints

| Method | Endpoint | Access | Purpose |
|---|---|---|---|
| GET | `/api/panels` | Logged-in roles | List accessible solar panels |
| POST | `/api/telemetry` | Logged-in roles | Store telemetry and evaluate thresholds |
| GET | `/api/telemetry/{panel_id}` | Logged-in roles | Get recent telemetry for a panel |
| GET | `/api/alerts` | Logged-in roles | List accessible alerts |
| PATCH | `/api/alerts/{alert_id}/resolve` | Technician, Admin | Resolve an alert |
| GET | `/api/maintenance` | Logged-in roles | List maintenance tasks |
| POST | `/api/maintenance` | Technician, Admin | Schedule maintenance |
| PATCH | `/api/maintenance/{task_id}` | Technician, Admin | Update maintenance status |
| GET/POST | `/api/admin/users` | Admin | List or create users |
| GET/PUT | `/api/admin/thresholds/{panel_id}` | Admin | View or save panel thresholds |
| GET | `/api/reports/{panel_id}.csv` | Logged-in roles | Export telemetry as CSV |

## Submit telemetry

`POST /api/telemetry`

Content-Type: `application/json`

Request body:

```json
{
  "panel_id": 1,
  "voltage": 36.5,
  "current": 5.2,
  "temperature": 42.0,
  "energy_generated": 8.4,
  "energy_consumed": 5.2,
  "battery_charge": 78
}
```

Required fields: `panel_id`, `voltage`, `current`, `temperature`.

Optional fields: `timestamp`, `energy_generated`, `energy_consumed`, `battery_charge`.

The server calculates:
- Power (W) = Voltage (V) × Current (A)
- Estimated efficiency (%) = Power (W) ÷ Panel capacity (W) × 100

The efficiency value is a simplified estimate based on configured panel capacity. Accurate PV conversion efficiency requires irradiance and module-area/reference-condition data, which are not currently included in the supplied project specification.

Example success response:

```json
{
  "message": "Telemetry stored",
  "data_id": 8,
  "calculated_power_w": 189.8,
  "calculated_efficiency_percent": 9.49
}
```

If a reading crosses a configured minimum or maximum threshold, the API creates an alert automatically.

## Schedule maintenance

`POST /api/maintenance`

```json
{
  "panel_id": 1,
  "scheduled_date": "2026-12-10",
  "description": "Inspect panel surface and wiring"
}
```

## Update maintenance status

`PATCH /api/maintenance/1`

```json
{"status":"In Progress"}
```

Allowed values: `Scheduled`, `In Progress`, `Completed`, `Cancelled`.

## Save a threshold

`PUT /api/admin/thresholds/1`

```json
{
  "metric": "temperature",
  "min_value": 0,
  "max_value": 70
}
```

Supported telemetry threshold metrics: `voltage`, `current`, `temperature`, `battery_charge`.

## Export report

`GET /api/reports/1.csv`

Downloads available telemetry records for panel 1 as a CSV file.

## Standard errors

- `400` – Missing or invalid request data
- `401` – Login required
- `403` – Role does not have permission
- `404` – Panel, alert, or task not found / inaccessible
- `409` – Duplicate email during user creation
