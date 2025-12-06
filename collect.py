import socket
import re
import json
import time
from sympy import symbols, solve, isprime
from Crypto.Util.number import getPrime, long_to_bytes
import sys

# Increase recursion depth just in case
sys.setrecursionlimit(2000)

def get_params():
    # Generate 256-bit prime
    # We want a prime where p = 3 mod 4 to make sqrt easy
    while True:
        p = getPrime(256)
        if p % 4 == 3:
            break

    def find_valid_point():
        while True:
            a = int(getPrime(32))
            b = int(getPrime(32))
            c = int(getPrime(32))

            # Solve for d in: c d^2 + a^2 d + (a b^2 + b c^2) = 0
            # Quadratic A d^2 + B d + C = 0
            A = c
            B = pow(a, 2, p)
            C = (a * pow(b, 2, p) + b * pow(c, 2, p)) % p

            # Discriminant Delta = B^2 - 4AC
            Delta = (pow(B, 2, p) - 4 * A * C) % p

            # Check if Delta is a quadratic residue
            if pow(Delta, (p-1)//2, p) == 1:
                # Sqrt
                sqrt_Delta = pow(Delta, (p+1)//4, p)

                # Solutions
                # d = (-B +/- sqrt_Delta) * (2A)^-1
                try:
                    inv_2A = pow(2 * A, -1, p)
                except ValueError:
                    continue

                d = ((-B + sqrt_Delta) * inv_2A) % p

                # Check
                G = [a, b, c, d]
                lhs = (a * pow(b, 2, p) + b * pow(c, 2, p) + c * pow(d, 2, p) + d * pow(a, 2, p)) % p
                if lhs == 0:
                    return G

    G = find_valid_point()
    O = find_valid_point()

    return p, G, O

def interact():
    host = "challenge.cnsc.com.vn"
    port = 31776

    try:
        # Note: The prompt implies the server might provide parameters, but experimental
        # verification (via `nc`) shows the server prompts "p = ", "G = ", "O = ".
        # Thus we implement the client-side generation and sending of parameters.
        # This allows for a potential "Weak Curve Attack" where we choose parameters
        # to facilitate solving the DLP.

        p, G, O = get_params()

        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(10)
        s.connect((host, port))

        # Read p =
        data = s.recv(1024).decode()
        if "p =" not in data:
            print(f"Error reading prompt, got: {data}")
            s.close()
            return None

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
    # Collecting multiple samples increases the probability of finding a curve with smooth order
    # capable of being solved via Pohlig-Hellman.
    # Users should ideally run this until enough relations are found.
    count = 20
    print(f"Collecting {count} samples...")
    for i in range(count):
        print(f"Iteration {i+1}/{count}")
        res = interact()
        if res:
            results.append(res)
        time.sleep(1)

    with open("captured.json", "w") as f:
        json.dump(results, f, indent=4)

    print(f"Done. Saved {len(results)} samples to captured.json")
