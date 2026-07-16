from monitors.hrc110 import HRC110Monitor
hrc = HRC110Monitor('COM3', 9600)

print (hrc.read_pressure())
