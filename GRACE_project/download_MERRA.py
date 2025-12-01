import requests

with open("subset_M2T1NXFLX_5.12.4_20251110_211904_.txt", "r") as f:
    urls = [line.strip() for line in f if line.startswith("http")]

for url in urls:
    filename = url.split("/")[-1]
    print(f"Downloading {filename}...")
    r = requests.get(url)
    with open(filename, "wb") as out:
        out.write(r.content)

print("Done.")
