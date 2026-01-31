import sys
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

FOUND_CODES = {200, 301, 302, 403}

def enum_dirs(target, wordlist):
    print(f"\n[+] Starting directory enumeration on: {target}")
    print("[*] Press Ctrl+C to stop.\n")

    # Session = արագ + կայուն
    s = requests.Session()
    s.headers.update({"User-Agent": "miniscan-dir-enum/1.0"})

    try:
        with open(wordlist, "r", encoding="utf-8", errors="ignore") as f:
            for raw in f:
                word = raw.strip()
                if not word or word.startswith("#"):
                    continue

                url = target.rstrip("/") + "/" + word

                try:
                    # (connect timeout, read timeout)
                    r = s.get(url, timeout=(2, 2), verify=False, allow_redirects=False)
                    if r.status_code in FOUND_CODES:
                        print(f"[FOUND] {url}  --> {r.status_code}")
                except requests.RequestException:
                    # connection refused, timeout, etc.
                    continue

    except KeyboardInterrupt:
        print("\n[!] Stopped by user (Ctrl+C). Exiting...")
        sys.exit(0)
    except FileNotFoundError:
        print("[-] Wordlist file not found")
        sys.exit(1)
    finally:
        s.close()


if __name__ == "__main__":
    target = input("Enter target URL (http/https): ").strip()
    wordlist = input("Enter wordlist path: ").strip()

    if not target.startswith("http"):
        print("[-] Please include http:// or https://")
        sys.exit(1)

    enum_dirs(target, wordlist)
