import json
import sys
from sage.all import *
from Crypto.Util.number import long_to_bytes

# Set a timeout for discrete log operations if needed, but usually we control the max factor size
# This script is intended to be run in a SageMath environment.

def solve_dlp():
    try:
        with open("captured.json", "r") as f:
            data = json.load(f)
    except FileNotFoundError:
        print("captured.json not found. Run collect.py first.")
        return

    moduli = []
    remainders = []

    print(f"Loaded {len(data)} samples.")

    for idx, entry in enumerate(data):
        try:
            p = int(entry["p"])
            G_coords = [int(x) for x in entry["G"]]
            O_coords = [int(x) for x in entry["O"]]
            P_coords = [int(x) for x in entry["P"]]

            Fp = GF(p)
            G = vector(Fp, G_coords)
            O = vector(Fp, O_coords)
            P = vector(Fp, P_coords)

            print(f"\n[{idx+1}] Analyzing sample with p (256-bit)...")

            # 1. Recover L
            # L is in the kernel of [G, O].
            # Also P is generated on the curve section defined by L.
            # Thus L is orthogonal to G, O, P.

            M = matrix(Fp, [G, O, P])
            rk = M.rank()
            if rk < 3:
                print("  Points G, O, P are linearly dependent. L is not unique. Skipping.")
                continue

            K = M.right_kernel()
            if K.dimension() != 1:
                print(f"  Kernel dimension is {K.dimension()}, expected 1. L is not unique. Skipping.")
                continue

            L = K.basis()[0]
            # print(f"  Recovered L: {L}")

            # 2. Map to Plane Cubic
            # Basis for the plane L*X = 0
            # We can use G, O, P as basis vectors since they are in the plane and independent.
            # Let X = u*G + v*O + w*P
            # Substitute into Surface Equation: a b^2 + b c^2 + c d^2 + d a^2 = 0

            R_poly = PolynomialRing(Fp, names='u,v,w')
            u, v, w = R_poly.gens()

            # Parametric coordinates
            X_par = u * G + v * O + w * P
            a, b, c, d = X_par[0], X_par[1], X_par[2], X_par[3]

            curve_eq = a * b**2 + b * c**2 + c * d**2 + d * a**2

            # 3. Construct Elliptic Curve
            try:
                # We need a point on the curve. G corresponds to (1, 0, 0).
                # Check if G is singular?
                # Using EllipticCurve_from_cubic usually handles smooth curves.
                # If singular, it might raise error or return singular model.

                # Check if curve_eq is singular
                # Gradient
                # ... Sage handles this in EllipticCurve_from_cubic

                # We use O = [0, 1, 0] as the origin for the Elliptic Curve
                # because O is the identity element in the group operations.
                EC_scheme = EllipticCurve_from_cubic(curve_eq, [0, 1, 0], morphism=True)
                EC = EC_scheme.codomain()

                # print(f"  Mapped to EC: {EC}")

                # 4. Compute Order
                # For 256-bit, this uses SEA algorithm. might take a few seconds.
                try:
                    order = EC.order()
                    print(f"  Order: {order}")
                except Exception as e:
                    print(f"  Could not compute order (possibly singular or too slow): {e}")
                    # If singular, we might be able to solve easily!
                    # Check j-invariant or singularity
                    continue

                # 5. Factor Order
                # We are looking for small factors to apply Pohlig-Hellman
                # We want factors up to, say, 2^50.
                # factorization() in Sage is efficient for small factors (ECM).

                factors = list(factor(order))
                # print(f"  Factors: {factors}")

                # 6. Map Points to EC
                # G_uvw = [1, 0, 0] -> G_ec
                # P_uvw = [0, 0, 1] -> P_ec

                G_ec = EC_scheme([1, 0, 0])
                P_ec = EC_scheme([0, 0, 1])

                # 7. Solve DLP for small factors
                for p_factor, exponent in factors:
                    prime_pow = p_factor ** exponent

                    # Heuristic limit: 50 bits (~10^15 operations, feasible with BSGS/Rho in Sage)
                    if p_factor > 2**50:
                        continue

                    print(f"    Solving modulo {prime_pow}...")

                    # Move to subgroup
                    cofactor = order // prime_pow
                    base = cofactor * G_ec
                    target = cofactor * P_ec

                    try:
                        # discrete_log(target, base, ord=prime_pow)
                        # Sage's discrete_log uses BSGS or Rho
                        dl = base.discrete_log(target, ord=prime_pow)

                        # Check consistency
                        if (dl * base) != target:
                            print("      Check failed!")
                            continue

                        # Add to CRT list
                        # Only if coprime to existing moduli (or consistent)
                        # For simplicity, just append and we deal with it later or assume distinct primes.
                        # Actually, if we have multiple samples, we might get same factors?
                        # No, random curves have different orders.

                        moduli.append(prime_pow)
                        remainders.append(dl)
                        print(f"      Recovered: {dl} mod {prime_pow}")

                    except ValueError:
                        print("      DLP failed (not in subgroup?)")
                    except Exception as e:
                        print(f"      Error: {e}")

            except Exception as e:
                print(f"  Failed to map/solve this curve: {e}")

        except Exception as e:
            print(f"  Skipping sample due to error: {e}")

    # 8. Combine Results via CRT
    print("\nCombining collected congruences...")
    if not moduli:
        print("No relations found.")
        return

    # Filter/Merge
    # We might have conflicting or duplicate moduli.
    # Simple strategy: use `crt` on the whole list. Sage `crt` handles list.

    try:
        final_val = crt(remainders, moduli)
        total_mod = lcm(moduli) # CRT modulus is LCM

        print(f"Combined Result: {final_val}")
        print(f"Modulo: {total_mod}")
        print(f"Modulo bits: {total_mod.nbits()}")

        # Check if enough bits
        # Flag is 36 bytes = 288 bits.
        if total_mod.nbits() < 288:
            print("Warning: Modulo is smaller than expected flag size (288 bits).")
            print("You need more samples/factors.")

        # Convert to bytes
        try:
            flag_bytes = long_to_bytes(int(final_val))
            print(f"Flag candidate: {flag_bytes}")

            # Try to decode
            try:
                print(f"Decoded: {flag_bytes.decode()}")
            except:
                pass
        except:
            print("Could not convert to bytes.")

    except Exception as e:
        print(f"CRT failed (inconsistent relations?): {e}")

if __name__ == "__main__":
    solve_dlp()
