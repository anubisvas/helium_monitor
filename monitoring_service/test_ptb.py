import requests

try:
    r = requests.get("https://api.telegram.org",
                     proxies={"https":"socks5://72.195.114.184:4145"},
                     verify=False)
    print("REQUESTS OK:", r.status_code)
except Exception as e:
    print("REQUESTS ERROR:", e)
