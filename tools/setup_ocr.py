"""Install pinned Apache-2.0 Chinese language data into the selected Python runtime."""

import hashlib
import sys
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4

ROOT = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/"
FILES = {
    "LICENSE": "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
    "chi_sim.traineddata": "a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730",
}


def install(prefix):
    dest = prefix / "share" / "fundradar-ocr"
    dest.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        path = dest / name
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == digest:
            continue
        with urlopen(ROOT + name, timeout=30) as response:
            raw = response.read(3_000_000)
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"Invalid checksum for {name}")
        temp = dest / uuid4().hex
        temp.write_bytes(raw)
        temp.replace(path)


if __name__ == "__main__":
    install(Path(sys.prefix))
