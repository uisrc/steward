# Copyright 2026 Chi-kwan Chan
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.


"""Find the version of this software, independent of the caller's project."""

from importlib.metadata import distributions
import os
from pathlib import Path
import re
import subprocess


def describe(root):
    """Use a release tag reachable from HEAD in the software checkout."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
               GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1",
               GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1")
    cmd = ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false",
           "describe", "--tags", "--always", "--long", "--dirty",
           "--match", "v[0-9]*.[0-9]*.[0-9]*", "--exclude", "v*[!0-9.]*",
           "--exclude", "v*.*.*.*"]
    length = 8
    while True:
        text = subprocess.check_output([*cmd, f"--abbrev={length}"], cwd=root,
                                       env=env, stderr=subprocess.DEVNULL,
                                       text=True).strip()
        dirty = text.endswith("-dirty")
        name = text.removesuffix("-dirty")
        if name.startswith("v"):
            tag, count, node = name[1:].rsplit("-", 2)
            if count == "0":
                return tag + ("+dirty" if dirty else "")
            prefix = f"{tag}+{count}."
            node = node[1:]
        else:
            prefix, node = "0+untagged.", name

        # Python drops leading zeros from an all-numeric local segment.
        if not re.fullmatch("0[0-9]+", node) or len(node) < length:
            return prefix + node + (".dirty" if dirty else "")
        length = len(node) + 1


def version():
    package = Path(__file__).resolve().parent
    # A wheel can be installed into mod/ in another Git repository.
    # Ignore the egg-info that setuptools leaves in a source checkout.
    for dist in distributions(name="steward", path=[str(package.parent)]):
        if dist.read_text("WHEEL") is not None:
            return dist.version

    if package.parent.name != "mod":
        return "0+unknown"

    root = package.parents[1]
    if (root / ".git").exists():
        try:
            return describe(root)
        except (OSError, subprocess.CalledProcessError):
            pass

    info = root / "PKG-INFO"
    if info.is_file():
        from email.parser import BytesHeaderParser
        with info.open("rb") as f:
            return BytesHeaderParser().parse(f)["Version"]
    return "0+unknown"


__version__ = version()
