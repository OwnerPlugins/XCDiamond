# -*- coding: utf-8 -*-
"""Ed25519 signatures (RFC 8032) in pure Python 2/3: no library needed on the receiver.
Used by updater.py to check that an update package was signed by the developer.
Slow compared with C code (about a second on a small receiver), but it runs once per update,
in a thread. Written from the RFC 8032 reference algorithm."""

import binascii
import hashlib

_P = 2 ** 255 - 19
_Q = 2 ** 252 + 27742317777372353535851937790883648493


def _inv(x):
    return pow(x, _P - 2, _P)


_D = -121665 * _inv(121666) % _P
_SQRT_M1 = pow(2, (_P - 1) // 4, _P)


def _from_le(data):
    return int(
        binascii.hexlify(
            bytearray(
                reversed(
                    bytearray(data)))),
        16) if data else 0


def _to_le(n, length):
    raw = binascii.unhexlify(("%0" + str(length * 2) + "x") % n)
    return bytes(bytearray(reversed(bytearray(raw))))


def _add(P, Q):
    A = (P[1] - P[0]) * (Q[1] - Q[0]) % _P
    B = (P[1] + P[0]) * (Q[1] + Q[0]) % _P
    C = 2 * P[3] * Q[3] * _D % _P
    D = 2 * P[2] * Q[2] % _P
    E, F, G, H = B - A, D - C, D + C, B + A
    return (E * F % _P, G * H % _P, F * G % _P, E * H % _P)


def _mul(s, P):
    Q = (0, 1, 1, 0)
    while s > 0:
        if s & 1:
            Q = _add(Q, P)
        P = _add(P, P)
        s >>= 1
    return Q


def _equal(P, Q):
    return (P[0] * Q[2] - Q[0] * P[2]) % _P == 0 and (P[1]
                                                      * Q[2] - Q[1] * P[2]) % _P == 0


def _recover_x(y, sign):
    if y >= _P:
        return None
    x2 = (y * y - 1) * _inv(_D * y * y + 1)
    if x2 == 0:
        return None if sign else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P != 0:
        x = x * _SQRT_M1 % _P
    if (x * x - x2) % _P != 0:
        return None
    if (x & 1) != sign:
        x = _P - x
    return x


_GY = 4 * _inv(5) % _P
_GX = _recover_x(_GY, 0)
_G = (_GX, _GY, 1, _GX * _GY % _P)


def _decompress(s):
    if len(s) != 32:
        return None
    y = _from_le(s)
    sign = y >> 255
    y &= (1 << 255) - 1
    x = _recover_x(y, sign)
    if x is None:
        return None
    return (x, y, 1, x * y % _P)


def _compress(P):
    zinv = _inv(P[2])
    x, y = P[0] * zinv % _P, P[1] * zinv % _P
    return _to_le(y | ((x & 1) << 255), 32)


def _hash_q(data):
    return _from_le(hashlib.sha512(data).digest()) % _Q


def verify(public, message, signature):
    """True when signature (64 bytes) of message was made with the key of public (32 bytes)."""
    try:
        public, signature = bytes(public), bytes(signature)
        if len(public) != 32 or len(signature) != 64:
            return False
        A = _decompress(public)
        R = _decompress(signature[:32])
        if A is None or R is None:
            return False
        s = _from_le(signature[32:])
        if s >= _Q:
            return False
        h = _hash_q(signature[:32] + public + message)
        return _equal(_mul(s, _G), _add(R, _mul(h, A)))
    except Exception:
        return False


# ---- signing: used only by the release tool on the developer's computer ----
def _expand(secret):
    h = hashlib.sha512(secret).digest()
    a = _from_le(h[:32])
    a &= (1 << 254) - 8
    a |= 1 << 254
    return a, h[32:]


def public_key(secret):
    a, _prefix = _expand(secret)
    return _compress(_mul(a, _G))


def sign(secret, message):
    a, prefix = _expand(secret)
    A = _compress(_mul(a, _G))
    r = _hash_q(prefix + message)
    Rs = _compress(_mul(r, _G))
    h = _hash_q(Rs + A + message)
    return Rs + _to_le((r + h * a) % _Q, 32)
