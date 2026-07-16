from pysnmp.hlapi import *

class UPSMonitor:

    def __init__(self, ip, community, timeout=2):
        self.ip = ip
        self.community = community

    def get_oid(self, oid):
        iterator = getCmd(
            SnmpEngine(),
            CommunityData(self.community),
            UdpTransportTarget((self.ip, 161)),
            ContextData(),
            ObjectType(ObjectIdentity(oid))
        )
        errorIndication, errorStatus, errorIndex, varBinds = next(iterator)
        if varBinds:
            return int(varBinds[0][1])
        return None

    def read(self):
        status = self.get_oid("1.3.6.1.2.1.33.1.2.1.0")
        load = self.get_oid("1.3.6.1.2.1.33.1.4.4.1.5.1")
        return {
            "status": status,
            "load": load
        }
