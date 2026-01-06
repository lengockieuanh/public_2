import socket
import re
import json
import time
from sympy import symbols, solve, isprime
from Crypto.Util.number import getPrime, long_to_bytes
import sys
import os

# Increase recursion depth just in case
sys.setrecursionlimit(2000)

def get_random_params():
    # Fallback if params.json not found
    while True:
        p = getPrime(256)
        if p % 4 == 3:
            break

    def find_valid_point():
        while True:
            a = int(getPrime(32))
            b = int(getPrime(32))
            c = int(getPrime(32))

            A = c
            B = pow(a, 2, p)
            C = (a * pow(b, 2, p) + b * pow(c, 2, p)) % p

            Delta = (pow(B, 2, p) - 4 * A * C) % p

            if pow(Delta, (p-1)//2, p) == 1:
                sqrt_Delta = pow(Delta, (p+1)//4, p)
                try:
                    inv_2A = pow(2 * A, -1, p)
                except ValueError:
                    continue
                d = ((-B + sqrt_Delta) * inv_2A) % p
                return [a, b, c, d]

    G = find_valid_point()
    O = find_valid_point()
    return p, G, O

def interact(p, G, O):
    host = "challenge.cnsc.com.vn"
    port = 31776

    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(10)
        s.connect((host, port))

        # Read p =
        data = s.recv(1024).decode()
        if "p =" not in data:
            # Maybe server just waits for input?
            pass

        # Send p
        s.sendall(f"{p}\n".encode())

        # Read G =
        data = s.recv(1024).decode()

        # Send G
        s.sendall(f"{G[0]},{G[1]},{G[2]},{G[3]}\n".encode())

        # Read O =
        data = s.recv(1024).decode()

        # Send O
        s.sendall(f"{O[0]},{O[1]},{O[2]},{O[3]}\n".encode())

        # Read P = ...
        data = ""
        while "P =" not in data:
            chunk = s.recv(1024).decode()
            if not chunk:
                break
            data += chunk

        print(f"Received output from server.")
        s.close()

        match = re.search(r"P = \[(\d+), (\d+), (\d+), (\d+)\]", data)
        if match:
            P = [int(match.group(1)), int(match.group(2)), int(match.group(3)), int(match.group(4))]
            return {"p": p, "G": G, "O": O, "P": P}
        else:
            print(f"Failed to parse P from: {data}")
            return None

    except Exception as e:
        print(f"Interaction failed: {e}")
        return None

if __name__ == "__main__":
    results = []

    # Try to load pre-generated parameters (e.g. from Sage script)
    params_list = []
    if os.path.exists("params.json"):
        print("Loading parameters from params.json...")
        with open("params.json", "r") as f:
            params_list = json.load(f)
    else:
        print("params.json not found. Generating random parameters (less likely to be weak)...")
        # Generate 10 random sets
        for _ in range(10):
            p, G, O = get_random_params()
            params_list.append({"p": p, "G": G, "O": O})

    print(f"Processing {len(params_list)} parameter sets...")

    for i, entry in enumerate(params_list):
        print(f"Iteration {i+1}/{len(params_list)}")
        res = interact(entry["p"], entry["G"], entry["O"])
        if res:
            results.append(res)
        time.sleep(1)

    with open("captured.json", "w") as f:
        json.dump(results, f, indent=4)

    print(f"Done. Saved {len(results)} samples to captured.json")
