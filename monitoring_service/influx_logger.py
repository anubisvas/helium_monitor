from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

from datetime import datetime, timezone


class InfluxLogger:

    FLOAT_FIELDS = [
        "hrc_pressure",
        "scm_temp",

        "compressor_hp",
        "compressor_lp",
        "delta_pressure",

        "helium_temp",
        "motor_current",

        "coolant_in",
        "coolant_out",
        "oil_temp",

        "ups_load",
        "inverter_frequency"
    ]

    INT_FIELDS = [
        "comp_status",
        "comp_running",
        "warnings",
        "errors"
    ]

    def __init__(self, url, token, org, bucket):

        self.bucket = bucket
        self.org = org

        print(
            f"Influx config: url={url}, org={org}, bucket={bucket}",
            flush=True
        )

        self.client = InfluxDBClient(
            url=url,
            token=token,
            org=org
        )

        self.write_api = self.client.write_api(
            write_options=SYNCHRONOUS
        )

    def log(self, data):

        point = Point("helium_monitor")

        fields_added = 0

        # FLOAT fields
        for key in self.FLOAT_FIELDS:

            value = data.get(key)

            if value is not None:

                point = point.field(
                    key,
                    float(value)
                )

                fields_added += 1

        # INTEGER fields
        for key in self.INT_FIELDS:

            value = data.get(key)

            if value is not None:

                point = point.field(
                    key,
                    int(value)
                )

                fields_added += 1

        # Если вообще нет доступных параметров,
        # не отправляем пустую точку.
        if fields_added == 0:
            return

        point = point.time(
            datetime.now(timezone.utc),
            WritePrecision.NS
        )

        self.write_api.write(
            bucket=self.bucket,
            org=self.org,
            record=point
        )

    def close(self):

        self.client.close()