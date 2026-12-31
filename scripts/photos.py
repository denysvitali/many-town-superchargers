"""Fetch the reviewed Commons photographs into out/photos. They stay out of Git."""

import json
import time
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from vehicle_fit import REFERENCES


def fetch(name):
    url = "https://commons.wikimedia.org/wiki/Special:Redirect/file/" + name
    for wait in (5, 15, 30, 0):
        try:
            request = Request(url, headers={"User-Agent": "vehicle-study/1.0"})
            with urlopen(request, timeout=30) as reply:
                return reply.read()
        except HTTPError as error:
            if error.code != 429 or not wait:
                raise
            time.sleep(wait)


def main(dest=Path("out/photos")):
    dest.mkdir(parents=True, exist_ok=True)
    for view in json.loads(REFERENCES.read_text()):
        path = dest / (view["view"] + ".jpg")
        if path.exists() and sha256(path.read_bytes()).hexdigest() == view["sha256"]:
            continue
        raw = fetch(view["source"].split("/wiki/File:")[1])
        if sha256(raw).hexdigest() != view["sha256"]:
            raise ValueError(f"{path.name} differs from the reviewed original")
        path.write_bytes(raw)
        time.sleep(1)


if __name__ == "__main__":
    main()
