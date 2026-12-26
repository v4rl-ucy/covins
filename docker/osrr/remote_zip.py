#!/usr/bin/env python3
"""Copy one member of a large remote zip file with HTTP range requests (resumable).

usage: remote_zip.py URL                 list the members
       remote_zip.py URL MEMBER OUTPUT   fetch one member and check its CRC
"""
import io
import os
import struct
import sys
import time
import zipfile
import zlib

import requests

CHUNK = 8 << 20


def fetch(url, first, last):
    """Return bytes first..last (inclusive), with retries."""
    for attempt in range(30):
        try:
            reply = requests.get(url, headers={"Range": f"bytes={first}-{last}"}, timeout=60)
            if reply.status_code == 206 and len(reply.content) == last - first + 1:
                return reply.content
        except requests.RequestException as error:
            print(f"retry {attempt}: {error}", file=sys.stderr)
        time.sleep(min(30, 2 + attempt))
    raise SystemExit("download failed")


class RemoteFile(io.RawIOBase):
    """Seekable read-only view of a remote file."""

    def __init__(self, url):
        super().__init__()
        self.url = url
        self.size = int(requests.head(url, allow_redirects=True, timeout=60).headers["Content-Length"])
        self.pos = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        self.pos = offset + (0, self.pos, self.size)[whence]
        return self.pos

    def readinto(self, buffer):
        count = min(len(buffer), self.size - self.pos)
        if count <= 0:
            return 0
        buffer[:count] = fetch(self.url, self.pos, self.pos + count - 1)
        self.pos += count
        return count


def main():
    url = sys.argv[1]
    archive = zipfile.ZipFile(io.BufferedReader(RemoteFile(url), buffer_size=1 << 20))
    if len(sys.argv) < 4:
        for info in archive.infolist():
            print(info.filename, info.file_size, info.compress_type)
        return
    info = archive.getinfo(sys.argv[2])
    header = fetch(url, info.header_offset, info.header_offset + 29)
    name_len, extra_len = struct.unpack("<HH", header[26:30])
    start = info.header_offset + 30 + name_len + extra_len
    part = sys.argv[3] + ".part"
    done = os.path.getsize(part) if os.path.exists(part) else 0
    with open(part, "ab") as out:
        while done < info.compress_size:
            last = min(done + CHUNK, info.compress_size) - 1
            out.write(fetch(url, start + done, start + last))
            out.flush()
            done = last + 1
    crc = 0
    inflate = zlib.decompressobj(-15) if info.compress_type == zipfile.ZIP_DEFLATED else None
    with open(part, "rb") as raw, open(sys.argv[3], "wb") as out:
        for block in iter(lambda: raw.read(CHUNK), b""):
            data = inflate.decompress(block) if inflate else block
            crc = zlib.crc32(data, crc)
            out.write(data)
    if crc != info.CRC:
        raise SystemExit(f"CRC mismatch in {sys.argv[3]}")
    os.remove(part)
    print(f"{sys.argv[3]}: {info.file_size} bytes, CRC ok")


if __name__ == "__main__":
    main()
