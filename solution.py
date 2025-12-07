from pwn import *
import random
from Crypto.Util.number import getPrime, long_to_bytes
import sys

# Ensure recursion limit is high enough if needed, though iterative used
sys.setrecursionlimit(2000)

def solve():
    context.log_level = 'info'

    print("[*] Generating 256-bit prime...")
    p = getPrime(256)
    print(f"[*] p = {p}")

    # Generate G, O in the subgroup: x1=0, x2*x3 + x0^2 = 0
    # x0 = 1, x1 = 0, x2 = k, x3 = -1/k
    while True:
        kG = random.randint(2, p-1)
        kO = random.randint(2, p-1)
        if kG != kO: break

    def mk_pt(k):
        inv = pow(k, -1, p)
        val_x3 = (-inv) % p
        return [1, 0, k, val_x3]

    G = mk_pt(kG)
    O = mk_pt(kO)

    print(f"[*] G: {G}")
    print(f"[*] O: {O}")

    try:
        r = remote('challenge.cnsc.com.vn', 31364)

        r.recvuntil(b'p = ')
        r.sendline(str(p).encode())

        r.recvuntil(b'G = ')
        r.sendline(f"{G[0]},{G[1]},{G[2]},{G[3]}".encode())

        r.recvuntil(b'O = ')
        r.sendline(f"{O[0]},{O[1]},{O[2]},{O[3]}".encode())

        r.recvuntil(b'P = ')
        line = r.recvline().strip().decode()
        # Expect format: [123, 456, 789, 101]
        print(f"[*] Raw Output: {line}")
        P_vals = eval(line)

        # Check if in subgroup (x1 == 0)
        # Note: server output might be normalized or scaled.
        # But if x1=0, it should stay 0 under scaling (unless P=(0,0,0,0) invalid).
        if P_vals[1] == 0:
            print("[+] P is in the subgroup!")
            # Solve DLP in (Fp, +)
            # P corresponds to kP = x2/x0
            # kP = (k_flag * (kG - kO) + kO) ? No.
            # Group law: P_a + P_b = P_{a+b-o}
            # Identity is O (param kO).
            # Mapping phi(P) = k - kO.
            # phi(P) = flag * phi(G)
            # (kP - kO) = flag * (kG - kO)

            # Normalize P
            inv_x0 = pow(P_vals[0], -1, p)
            kP = (P_vals[2] * inv_x0) % p

            diff_P = (kP - kO) % p
            diff_G = (kG - kO) % p

            # flag = diff_P / diff_G
            inv_G = pow(diff_G, -1, p)
            flag_val = (diff_P * inv_G) % p

            print(f"[*] Recovered scalar: {flag_val}")
            try:
                flag = long_to_bytes(flag_val)
                print(f"[+] Flag: {flag.decode()}")
            except Exception as e:
                print(f"[-] Decode failed: {e}")
                print(f"[-] Bytes: {long_to_bytes(flag_val)}")

        else:
            print("[-] P left the subgroup (x1 != 0).")
            print(f"    P = {P_vals}")

        r.close()

    except Exception as e:
        print(f"[-] Error: {e}")

if __name__ == '__main__':
    solve()
