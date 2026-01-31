import socket
import sys
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

# 🔗 Hardcoded online wordlist
WORDLIST_URL = "https://raw.githubusercontent.com/danielmiessler/SecLists/master/Discovery/DNS/subdomains-top1million-5000.txt"

def load_words():
    try:
        r = requests.get(WORDLIST_URL, timeout=10)
        lines = r.text.splitlines()
        return [w.strip() for w in lines if w.strip()]
    except:
        print("[-] Could not download wordlist")
        sys.exit(1)

def resolve_subdomain(fqdn):
    try:
        socket.setdefaulttimeout(2)
        socket.gethostbyname(fqdn)
        return True
    except:
        return False

def main():
    domain = input("Enter domain (example.com): ").strip().lower()

    words = load_words()
    print(f"\n[+] Loaded {len(words)} words from URL")
    print(f"[+] Starting subdomain enum on {domain}\n")

    try:
        with ThreadPoolExecutor(max_workers=50) as ex:
            future_map = {
                ex.submit(resolve_subdomain, f"{w}.{domain}"): f"{w}.{domain}"
                for w in words
            }

            for future in as_completed(future_map):
                sub = future_map[future]
                if future.result():
                    print(f"[FOUND] {sub}")

    except KeyboardInterrupt:
        print("\n[!] Stopped by user")
        sys.exit(0)

if __name__ == "__main__":
    main()
