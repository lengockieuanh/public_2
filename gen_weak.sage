from sage.all import *
import json
import random

def generate_params():
    print("Generating parameters...")
    # We want p = 3 mod 4 for easy sqrt, though not strictly necessary for the challenge
    while True:
        p = random_prime(2^256 - 1, False, 2^255)
        if p % 4 == 3:
            break

    Fp = GF(p)

    def get_random_point():
        while True:
            # Random a, b, c
            a = Fp.random_element()
            b = Fp.random_element()
            c = Fp.random_element()

            # Equation: a b^2 + b c^2 + c d^2 + d a^2 = 0
            # d (c d + a^2) + (a b^2 + b c^2) = 0
            # This is quadratic in d? No.
            # a b^2 + b c^2 + c d^2 + d a^2 = 0
            # c d^2 + a^2 d + (a b^2 + b c^2) = 0
            # Quadratic: A d^2 + B d + C = 0

            A = c
            B = a**2
            C = a * b**2 + b * c**2

            if A == 0:
                if B != 0:
                    d = -C / B
                    return [a, b, c, d]
                continue

            Delta = B**2 - 4 * A * C
            if is_square(Delta):
                d = (-B + sqrt(Delta)) / (2 * A)
                return [a, b, c, d]

    G = get_random_point()
    O = get_random_point()

    # Check linear independence to ensure L is not degenerate (rank < 2)
    # Actually server code doesn't check, but we want well-defined behavior
    M = matrix(Fp, [G, O])
    if M.rank() < 2:
        return generate_params()

    return p, G, O

if __name__ == "__main__":
    # Generate a batch of parameters
    params_list = []
    count = 10
    print(f"Generating {count} parameter sets...")

    for i in range(count):
        p, G, O = generate_params()
        entry = {
            "p": int(p),
            "G": [int(x) for x in G],
            "O": [int(x) for x in O]
        }
        params_list.append(entry)
        print(f"  Set {i+1} generated.")

    with open("params.json", "w") as f:
        json.dump(params_list, f, indent=4)

    print("Saved to params.json")
