# Implementation mapping to the supplied PBL documents

| Documented capability | Prototype implementation |
|---|---|
| User, Technician, Admin roles | Session login and role checks |
| Panel inventory | `solar_panels` table and `/api/panels` |
| Voltage/current/power/temperature telemetry | `energy_data` table and `POST /api/telemetry` |
| Battery state | `battery_charge` telemetry field |
| Energy generated vs consumed | `energy_generated`, `energy_consumed` fields |
| Configurable threshold alerting | `thresholds`, `alerts`, automatic evaluation |
| Fault diagnosis and maintenance | `maintenance` table and maintenance API |
| User management | Admin user API |
| System settings | `system_settings` table |
| Performance reports | Report record and CSV export |
| Sensor acquisition layer | API endpoint; physical device connection is a future integration task |

The supplied report lists PDF exports as an objective and hardware sensors such as ESP32/Arduino, INA219 and DS18B20 as possible acquisition hardware. The current code is a software prototype and does not claim physical sensor connectivity or PDF report generation.
