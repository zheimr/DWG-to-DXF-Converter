"""Download the drawings for test_corpus.py into tests/corpus."""
import hashlib
import http.client
import sys
import time
import urllib.request
from pathlib import Path

COMMIT = "7a10fa3516e88af79794a40c11a3e02b3eb7f549"
BASE = f"https://raw.githubusercontent.com/DomCR/ACadSharp/{COMMIT}/samples/"
SHA256 = {
    "sample_AC1009.dwg": "cc396f66d4dbfc4f535a9c413e5b310a43d953bdac1749c1055b3c865786d710",
    "sample_AC1014.dwg": "d1ec4519be14ac49ecab5ec024ad951271e00261a1851f623a784a97ba6ede73",
    "sample_AC1015.dwg": "8ffbdc713f5838cbbb1596a8422e2b607e5c9e79921e852cbb5abee4af76ea4e",
    "sample_AC1015_ascii.dxf": "4f7d7f0d3957d4d32c6c43e4c600eea8e90fc0fcb1b36b11256095a9789a923f",
    "sample_AC1018.dwg": "7d26f908516ec5fb89cc8054af33aff233b68a7b63208bbc5b7f9f4d9bff9866",
    "sample_AC1018_ascii.dxf": "71117bafa8f0d9816607768c8fb21676c83f99892c537711a68c24aa7e06e798",
    "sample_AC1021.dwg": "70b5efec9a3c230a9892e810154a760fe72311b1e730fb582f22950135da770a",
    "sample_AC1021_ascii.dxf": "39ebdd9a48fef7a6240a04e3b5ca6d45ba5bb30b560fb9dadf26774e1af83731",
    "sample_AC1024.dwg": "53ecc28e54ff0bbfb022989c47fd1cb16eb07a98825309b66cdf316d900fe4ce",
    "sample_AC1024_ascii.dxf": "c97e857047ad4cecd84754ea1a8638e47508e339fd489f1e895ee7332127b372",
    "sample_AC1027.dwg": "4c63508dd794d5cdfb56c60aded47928999b02619ea8c2ef435a4b74e60d24d6",
    "sample_AC1027_ascii.dxf": "4f26752008643642c37f7bab410b23cfd8b6dd9ee3aaa19746b612ea956b61e6",
    "sample_AC1032.dwg": "0e8faaca949c9429c92240082d9ea4d3524aca5baf7c7815ec439245c321b528",
    "sample_AC1032_ascii.dxf": "c2934f616ecd7097e773b85e5d6e0548d21ccc635abcc8e7276f7d4a585a7ae2",
}


def download(url: str, attempts: int = 5) -> bytes:
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return response.read()
        except (OSError, http.client.HTTPException) as error:
            if attempt == attempts:
                sys.exit(f"{url}: {error}")
            time.sleep(5 * attempt)


def main() -> None:
    target = Path(__file__).parent / "corpus"
    target.mkdir(exist_ok=True)
    for name, expected in SHA256.items():
        path = target / name
        if not path.exists():
            path.write_bytes(download(BASE + name))
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != expected:
            path.unlink()
            sys.exit(f"{name}: checksum mismatch ({actual})")
    print(f"{len(SHA256)} files in {target}")


if __name__ == "__main__":
    main()
