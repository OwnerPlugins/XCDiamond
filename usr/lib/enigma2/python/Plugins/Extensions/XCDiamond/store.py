# -*- coding: utf-8 -*-
"""Small shared helpers with no Enigma2 dependency:
- load_json / save_json: JSON files written atomically (tmp + rename), errors logged;
- TTLCache: bounded cache with expiry (least recently used entries go first), thread safe."""

import json
import os
import threading
import time


def load_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (IOError, OSError, ValueError):
        return default


def save_json(path, data, private=False):
    """Write data to path atomically. private=True: readable by root only (credentials, tokens).
    Returns True when saved; errors are logged, never raised."""
    tmp = "%s.%d.tmp" % (path, threading.current_thread().ident or 0)
    try:
        folder = os.path.dirname(path)
        if folder and not os.path.isdir(folder):
            os.makedirs(folder)
        with open(tmp, "w") as f:
            json.dump(data, f)
        if private:
            try:
                os.chmod(tmp, 0o600)
            except OSError:
                pass
        os.rename(tmp, path)
        return True
    except (IOError, OSError, TypeError, ValueError) as e:
        print("[XCDiamond] cannot save %s: %s" % (path, e))
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def write_private(path, text):
    """Write a small text file readable by root only (atomic)."""
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.rename(tmp, path)


class TTLCache(object):
    """key -> value with a per-entry lifetime and a maximum number of entries."""

    def __init__(self, max_entries=64):
        self.max_entries = max_entries
        self._data = {}                  # key -> [stored_at, last_used, value]
        self._lock = threading.Lock()

    def get(self, key, max_age):
        now = time.time()
        with self._lock:
            hit = self._data.get(key)
            if hit is None:
                return None
            if now - hit[0] >= max_age:
                del self._data[key]
                return None
            hit[1] = now
            return hit[2]

    def put(self, key, value):
        now = time.time()
        with self._lock:
            self._data[key] = [now, now, value]
            if len(self._data) > self.max_entries:
                oldest = sorted(self._data, key=lambda k: self._data[k][1])
                for k in oldest[:len(self._data) - self.max_entries]:
                    del self._data[k]

    def purge(self, max_age):
        """Drop the entries older than max_age seconds."""
        limit = time.time() - max_age
        with self._lock:
            for k in [k for k, v in self._data.items() if v[0] < limit]:
                del self._data[k]

    def clear(self):
        with self._lock:
            self._data.clear()

    def __len__(self):
        return len(self._data)
