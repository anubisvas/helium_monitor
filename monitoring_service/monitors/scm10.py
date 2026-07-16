import requests
import xml.etree.ElementTree as ET

class SCM10Monitor:

    def __init__(self, ip):
        self.url = f"http://{ip}/status.xml"

    def read_temperature(self):
        try:
            r = requests.get(self.url, timeout=3)
            root = ET.fromstring(r.text)

            temp = root.find("temp0")
            if temp is not None:
                return float(temp.text)

            return None

        except:
            return None