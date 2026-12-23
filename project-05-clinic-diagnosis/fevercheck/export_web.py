import os
import shutil

from .kb import KB_PATH

WEB_DATA = os.path.join(os.path.dirname(__file__), "..", "web", "data", "knowledge.json")


def main():
    shutil.copyfile(KB_PATH, WEB_DATA)
    print("copied knowledge base to web/data/knowledge.json")


if __name__ == "__main__":
    main()
