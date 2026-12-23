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


"""Parse markers and private configuration at the input boundary."""

import re
import tomllib
from datetime import date

from .files import Error

MARKER = ".steward.toml"
STATES = ("idea", "active", "waiting", "parked", "done", "archived")
FIELDS = ("question", "finding", "next", "evidence")


def name(value):
    return (isinstance(value, str) and value.strip() and value.isprintable()
            and not value.startswith(".") and "/" not in value
            and "\\" not in value)


def identifier(value):
    return isinstance(value, str) and re.fullmatch("[a-z0-9][a-z0-9-]*", value)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def iso(value):
    if type(value) is date:
        return value.isoformat()
    if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
                                               value):
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            pass
    return None


def check(ok, path, key):
    if not ok:
        raise Error(f"{path}: correct invalid or missing {key}")


def parse(raw, path):
    try:
        return tomllib.loads(raw.decode("utf-8"))
    except (UnicodeError, tomllib.TOMLDecodeError) as e:
        raise Error(f"{path}: correct UTF-8 TOML ({e})") from e


#==============================================================================
def marker(raw, path):
    """Return a validated marker with defaults for traversal and display."""
    data = parse(raw, path)
    check(identifier(data.get("id")), path, "id")
    data.setdefault("title", data["id"])
    data.setdefault("status", "idea")
    data.setdefault("publish", True)
    data.setdefault("children_path", ".")
    for key in ("title", "initials"):
        if key in data:
            check(nonempty(data[key]), path, key)
    for key in ("status", *FIELDS):
        if key in data:
            check(isinstance(data[key], str), path, key)
    if data["status"] not in STATES:
        data["status"] = "unknown"
    if "updated" in data:
        data["updated"] = iso(data["updated"])
        check(data["updated"], path, "updated")
    check(type(data["publish"]) is bool, path, "publish")
    layout = data["children_path"]
    check(layout == "." or name(layout), path, "children_path")
    return data
