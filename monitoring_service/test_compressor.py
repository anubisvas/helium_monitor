from monitors.compressor import CompressorMonitor
compressor = CompressorMonitor("192.168.2.10", 502, 1)
print(compressor.read_all())
warnings, errors = compressor.read_warnings_errors()
print("Warnings:", warnings)
print("Errors:", errors)
print(compressor.read_status())
