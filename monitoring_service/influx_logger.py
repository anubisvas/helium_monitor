from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS
from datetime import datetime, timezone


class InfluxLogger:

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

        self.write_api = self.client.write_api(write_options=SYNCHRONOUS)

    def log(self, data):
        #print("Writing:", data, flush=True)
        point = (
            Point("helium_monitor")

            .field("hrc_pressure", float(data["hrc_pressure"]))
            .field("scm_temp", float(data["scm_temp"]))
            .field("compressor_hp", float(data["compressor_hp"]))
            .field("compressor_lp", float(data["compressor_lp"]))
            .field("delta_pressure", float(data["delta_pressure"]))
            .field("helium_temp", float(data["helium_temp"]))
            .field("motor_current", float(data["motor_current"]))
            .field("coolant_in", float(data["coolant_in"]))
            .field("coolant_out", float(data["coolant_out"]))
            .field("oil_temp", float(data["oil_temp"]))
            .field("ups_load", float(data["ups_load"]))
            .field("comp_status", int(data["comp_status"]))
            .field("comp_running", int(data["comp_running"]))
            .field("warnings", int(data["warnings"]))
            .field("errors", int(data["errors"]))
            .field("inverter_frequency", float(data["inverter_frequency"]))

            .time(datetime.now(timezone.utc), WritePrecision.NS)
        )

        self.write_api.write(
            bucket=self.bucket,
            org=self.org,
            record=point
        )
        #print("Written OK", flush=True)

    def close(self):
        self.client.close()
