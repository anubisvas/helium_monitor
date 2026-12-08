
import os
import csv
import io
import logging

from datetime import datetime, timezone

import httpx

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("helium-web")

app = FastAPI(title="Helium Monitor")

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


INFLUX_URL = os.getenv(
    "INFLUX_URL",
    "http://influxdb:8086"
).rstrip("/")

INFLUX_TOKEN = os.getenv("INFLUX_TOKEN")
INFLUX_ORG = os.getenv("INFLUX_ORG")
INFLUX_BUCKET = os.getenv("INFLUX_BUCKET")

# Максимальный возраст показания, секунд.
# Настроить примерно на 3 интервала опроса оборудования.
STALE_SECONDS = int(
    os.getenv("MONITOR_STALE_SECONDS", "90")
)


FIELDS = {
    "hrc_pressure",
    "scm_temp",
    "compressor_hp",
    "compressor_lp",
    "delta_pressure",
    "coolant_in",
    "coolant_out",
    "oil_temp",
    "helium_temp",
    "motor_current",
    "ups_load",
    "inverter_frequency",
    "comp_status",
    "comp_running",
    "warnings",
    "errors",
}


COMPRESSOR_STATES = {
    0: "READY",
    2: "STARTING",
    3: "RUNNING",
    5: "STOPPING",
    6: "ERROR LOCKOUT",
    7: "ERROR",
    8: "HELIUM COOL DOWN",
    9: "POWER ERROR",
    16: "RECOVERED FROM ERROR",
}


def parse_influx_response(content):

    result = {}

    lines = [
        line for line in content.splitlines()
        if line.strip() and not line.startswith("#")
    ]

    reader = csv.DictReader(lines)

    for row in reader:

        field = row.get("_field")
        value = row.get("_value")
        timestamp = row.get("_time")

        if field not in FIELDS or value is None:
            continue

        if not timestamp:
            continue

        try:
            measured_at = datetime.fromisoformat(
                timestamp.replace("Z", "+00:00")
            )

            if measured_at.tzinfo is None:
                measured_at = measured_at.replace(
                    tzinfo=timezone.utc
                )

            if field in {
                "comp_status",
                "comp_running",
                "warnings",
                "errors",
            }:
                value = int(float(value))
            else:
                value = float(value)

            if field not in result or measured_at > result[field]["time"]:
                result[field] = {
                    "value": value,
                    "time": measured_at
                }

        except (ValueError, TypeError):
            logger.warning(
                "Invalid Influx value for %s: %s",
                field,
                value
            )

    return result


async def get_influx_status():

    if not all([
        INFLUX_TOKEN,
        INFLUX_ORG,
        INFLUX_BUCKET
    ]):
        raise RuntimeError("InfluxDB configuration is incomplete")

    query = f'''
from(bucket: "{INFLUX_BUCKET}")
    |> range(start: -7d)
    |> filter(fn: (r) =>
        r["_measurement"] == "helium_monitor"
    )
    |> last()
'''

    headers = {
        "Authorization": f"Token {INFLUX_TOKEN}",
        "Content-Type": "application/vnd.flux",
        "Accept": "application/csv",
    }

    async with httpx.AsyncClient(timeout=5.0) as client:

        response = await client.post(
            f"{INFLUX_URL}/api/v2/query",
            params={"org": INFLUX_ORG},
            headers=headers,
            content=query
        )

        response.raise_for_status()

    return parse_influx_response(response.text)


@app.get("/")
async def index(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={}
    )


@app.get("/api/status")
async def api_status():

    now = datetime.now(timezone.utc)

    try:
        measurements = await get_influx_status()

        data = {}

        for field in FIELDS:

            item = measurements.get(field)

            if item is None:
                data[field] = None
                continue

            age = (now - item["time"]).total_seconds()

            if age > STALE_SECONDS:
                data[field] = None
            else:
                data[field] = item["value"]

        timestamps = [
            item["time"]
            for item in measurements.values()
        ]

        last_update = max(timestamps) if timestamps else None

        monitor_online = (
            last_update is not None
            and (now - last_update).total_seconds() <= STALE_SECONDS
        )

        comp_status = data["comp_status"]
        comp_running = data["comp_running"]

        if comp_running == 1:
            compressor_state = "RUNNING"
        elif comp_status is not None:
            compressor_state = COMPRESSOR_STATES.get(
                comp_status,
                "UNKNOWN"
            )
        else:
            compressor_state = "N/A"

        return {
            "online": monitor_online,
            "compressor_state": compressor_state,
            "updated_at": (
                last_update.isoformat()
                if last_update else None
            ),
            "data": data
        }

    except Exception:

        logger.exception("Failed to retrieve monitoring status")

        return JSONResponse(
            status_code=503,
            content={
                "online": False,
                "compressor_state": "UNKNOWN",
                "updated_at": None,
                "data": {
                    field: None for field in FIELDS
                }
            }
        )
