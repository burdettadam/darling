"""Supply ld64 with the SDK version when libraries live in a staged runtime."""

import json
import os
from pathlib import Path
import re


sdk = Path(os.environ["DARLING_SRC"]) / "Developer/Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk"
version = json.loads((sdk / "SDKSettings.json").read_bytes())["Version"]
if not isinstance(version, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+){0,2}", version):
    raise SystemExit("Invalid Version in SDKSettings.json")
print(f"-Wl,-sdk_version,{version}")
