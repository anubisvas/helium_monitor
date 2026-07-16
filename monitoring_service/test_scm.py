from monitors.scm10 import SCM10Monitor
scm = SCM10Monitor("192.168.2.110")

while True:
    temp = scm.read_temperature()
    print ("Temperature:", temp)
