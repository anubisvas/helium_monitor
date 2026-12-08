
import os
import datetime


class DataLogger:

    HEADER = (
        "Date\tTime\tHRC_pressure(psi)\tHeliumT(C)\t"
        "HighP(psi)\tLowP(psi)\tDeltaP(psi)\t"
        "WaterIn(C)\tWaterOut(C)\tOilTemp(C)\t"
        "UPSLoad(%)\tMotorA(Amps)\tSCMtemp(K)\t"
        "Warnings\tErrors\tInvFreq(kHz)\n"
    )

    def __init__(self, log_dir="logs"):
        self.log_dir = log_dir
        os.makedirs(self.log_dir, exist_ok=True)

        self.filename = None
        self._update_filename()

    def _generate_filename(self):
        date = datetime.datetime.now().strftime("%Y%m%d")
        return os.path.join(self.log_dir, f"helium_{date}.dat")

    def _update_filename(self):
        new_filename = self._generate_filename()

        if new_filename != self.filename:
            self.filename = new_filename

        if not os.path.exists(self.filename):
            with open(self.filename, "w", encoding="utf-8") as f:
                f.write(self.HEADER)

    @staticmethod
    def _value(data, key):
        value = data.get(key)
        return value if value is not None else "N/A"

    def log(self, data):
        self._update_filename()

        now = datetime.datetime.now()

        values = [
            str(now.date()),
            now.strftime("%H:%M:%S"),
            self._value(data, "hrc_pressure"),
            self._value(data, "helium_temp"),
            self._value(data, "compressor_hp"),
            self._value(data, "compressor_lp"),
            self._value(data, "delta_pressure"),
            self._value(data, "coolant_in"),
            self._value(data, "coolant_out"),
            self._value(data, "oil_temp"),
            self._value(data, "ups_load"),
            self._value(data, "motor_current"),
            self._value(data, "scm_temp"),
            self._value(data, "warnings"),
            self._value(data, "errors"),
            self._value(data, "inverter_frequency"),
        ]

        with open(self.filename, "a", encoding="utf-8") as f:
            f.write("\t".join(map(str, values)) + "\n")
