from scapy.all import IP, TCP, sr1, send
import socket

TIMEOUT = 1

# ---------- INPUT ----------
target = input("Enter target IP: ").strip()
ports_input = input("Enter ports (e.g. 22,80,443 or 1-1000): ").strip()
# ---------------------------


def parse_ports(port_string):
    ports = set()

    for part in port_string.split(","):
        part = part.strip()

        if "-" in part:
            start, end = part.split("-")
            for p in range(int(start), int(end) + 1):
                if 1 <= p <= 65535:
                    ports.add(p)
        else:
            p = int(part)
            if 1 <= p <= 65535:
                ports.add(p)

    return sorted(ports)


ports = parse_ports(ports_input)


def syn_scan(ip, port):
    pkt = IP(dst=ip) / TCP(dport=port, flags="S")
    resp = sr1(pkt, timeout=TIMEOUT, verbose=False)

    if resp is None:
        return "FILTERED"

    if resp.haslayer(TCP):
        flags = resp[TCP].flags

        if flags == 0x12:  # SYN + ACK
            send(IP(dst=ip)/TCP(dport=port, flags="R"), verbose=False)
            return "OPEN"

        elif flags == 0x14:  # RST + ACK
            return "CLOSED"

    return "UNKNOWN"


def banner_grab(ip, port):
    try:
        s = socket.socket()
        s.settimeout(2)
        s.connect((ip, port))

        if port in [80, 443]:
            s.send(b"HEAD / HTTP/1.1\r\nHost: %b\r\n\r\n" % ip.encode())

        banner = s.recv(1024)
        s.close()

        return banner.decode(errors="ignore").strip()

    except Exception:
        return "No banner"


print(f"\n🔍 Scanning target: {target}")
print(f"🔢 Port range: {ports_input}\n")

open_found = 0

for port in ports:
    status = syn_scan(target, port)

    if status == "OPEN":
        open_found += 1
        print(f"[+] Port {port} OPEN")
        banner = banner_grab(target, port)
        print(f"    Banner: {banner}\n")

if open_found == 0:
    print("❌ No open ports found.")
else:
    print(f"✅ Scan finished. Open ports found: {open_found}")
