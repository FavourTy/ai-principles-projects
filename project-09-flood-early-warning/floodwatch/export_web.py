import os
import shutil

from .bn import KB

WEB = os.path.join(os.path.dirname(__file__), "..", "web", "data")


def main():
    for name in ("network.json", "places.json"):
        shutil.copyfile(os.path.join(KB, name), os.path.join(WEB, name))
    print("copied network.json and places.json to web/data")


if __name__ == "__main__":
    main()
