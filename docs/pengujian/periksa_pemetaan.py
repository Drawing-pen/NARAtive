import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from susun_test_case import load_results, resolve  # noqa: E402
from data_whitebox import WHITEBOX  # noqa: E402
from data_blackbox_api import BLACKBOX_API  # noqa: E402

BARU = ("test_auth_boundaries", "test_document_title")


def main():
    _, tests = load_results()
    bad = 0
    for name, cases in (("WB", WHITEBOX), ("BB", BLACKBOX_API)):
        n = 0
        for case in cases:
            if "grup" in case:
                continue
            n += 1
            for item in case["tes"]:
                if item.startswith(BARU):
                    continue
                if not resolve([item], tests):
                    bad += 1
                    print(f"{name}{n:03d} tidak cocok: {item}")
    print("selesai, petunjuk tidak cocok:", bad)


if __name__ == "__main__":
    main()
