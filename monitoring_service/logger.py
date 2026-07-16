import os
import datetime

class DataLogger:

    def __init__(self):
        self.filename = self._generate_filename()
        self._write_header()

    def _generate_filename(self):
        date = datetime.datetime.now().strftime("%Y%m%d")
        return f"logs/helium_{date}.dat"

    def _write_header(self):
        if not os.path.exists(self.filename):
            with open(self.filename, "w") as f:
                f.write(
                    "Date\tTime\tHRC_pressure(psi)\tHeliumT(C)\tHighP(psi)\tLowP(psi)\tDeltaP(psi)\tWaterIn(C) \
                    \tWaterOut(C)\tOilTemp(C)\tUPSLoad(%)\tMotorA(Amps)\tSCMtemp(K)\tWarnings&Errors\tInvFreq(kHz)\n")

    def log(self, data):
        now = datetime.datetime.now()
        with open(self.filename, "a") as f:
            f.write(
                f"{now.date()}\t{now.time():%H:%M:%S}\t"
                f"{data['hrc_pressure']}\t"
                f"{data['helium_temp']}\t"
                f"{data['compressor_hp']}\t"
                f"{data['compressor_lp']}\t"
                f"{data['delta_pressure']}\t"
                f"{data['coolant_in']}\t"
                f"{data['coolant_out']}\t"
                f"{data['oil_temp']}\t"
                f"{data['ups_load']}\t"
                f"{data['motor_current']}\t"
                f"{data['scm_temp']}\t"
                f"{data['warnings']}\t"
                f"{data['inverter_frequency']}\n"
            )
