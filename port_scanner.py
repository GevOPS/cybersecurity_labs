import socket

# Ask user for target IP
target_ip = input("Enter Metasploitable IP address: ")

# Output file
file_name = "scan_results.txt"

# Timeout for sockets
socket.setdefaulttimeout(0.5)

print(f"\nStarting port scan on {target_ip}\n")

with open(file_name, "w") as file:
    file.write(f"Port scan results for {target_ip}\n")
    file.write("-" * 40 + "\n")

    for port in range(1, 65536):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        result = s.connect_ex((target_ip, port))

        if result == 0:
            output = f"Port {port}: OPEN"
        else:
            output = f"Port {port}: CLOSED"

        print(output)
        file.write(output + "\n")

        s.close()

print(f"\nScan completed. Results saved in {file_name}")
