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
from urllib.parse import urlsplit

from .files import Error, regular

MARKER = ".steward.toml"
STATES = ("idea", "active", "waiting", "parked", "done", "archived")
FIELDS = ("question", "finding", "next", "evidence")
RELATIONS = ("uses", "verifies", "derived_from", "cites", "related")
PRESERVATION = ("pending", "at-risk", "verified", "recompute", "discard")
DEFAULTS = {"review_limit": 3, "min_seconds": 60, "daily_at": "00:00"}


def name(value):
    return (isinstance(value, str) and value.strip() and value.isprintable()
            and not value.startswith(".") and "/" not in value
            and "\\" not in value)


def identifier(value):
    return isinstance(value, str) and re.fullmatch("[a-z0-9][a-z0-9-]*", value)


def slug(title):
    return re.sub("[^a-z0-9]+", "-", title.lower()).strip("-")


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def branch(value):
    if not nonempty(value) or value.startswith(("-", "/")):
        return False
    if value.endswith((".", "/")) or value in ("HEAD", "@"):
        return False
    return (all(c.isprintable() and c not in " ~^:?*[\\"
                for c in value)
            and not any(s in value for s in ("..", "@{", "//"))
            and all(not p.startswith(".") and not p.endswith(".lock")
                    for p in value.split("/")))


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


def https(url):
    if not nonempty(url) or not url.isprintable() or " " in url or "\\" in url:
        return False
    try:
        parts = urlsplit(url)
        return (parts.scheme == "https" and parts.hostname
                and parts.username is None and parts.port != 0)
    except ValueError:
        return False


def check(ok, path, key):
    if not ok:
        raise Error(f"{path}: correct invalid or missing {key}")


def parse(raw, path):
    try:
        return tomllib.loads(raw.decode("utf-8"))
    except (UnicodeError, tomllib.TOMLDecodeError) as e:
        raise Error(f"{path}: correct UTF-8 TOML ({e})") from e


def table(data, key, path):
    value = data.get(key, {})
    check(isinstance(value, dict), path, key)
    return value


def clock(value):
    return isinstance(value, str) and re.fullmatch(
        r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value)


def settings(data, path, *, defaults=False):
    """Validate settings, allowing private metadata in a project marker."""
    for key, value in data.items():
        if key in ("review_limit", "min_seconds"):
            ok = type(value) is int and value >= (key == "review_limit")
        elif key == "daily_at":
            ok = clock(value)
        elif defaults:
            continue
        elif key == "branch":
            ok = branch(value)
        elif key == "storage":
            for field, loc in table(data, key, path).items():
                if field == "purge_days":
                    ok = type(loc) is int
                else:
                    ok = (field in ("home", "work", "scratch", "archive")
                          and isinstance(loc, str))
                check(ok, path, "storage." + field)
            continue
        else:
            ok = False
        check(ok, path, ("defaults." if defaults else "") + key)
    return data


def config(path):
    if regular(path):
        return settings(parse(path.read_bytes(), path), path)
    return {}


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

    settings(table(data, "defaults", path), path, defaults=True)
    relations = table(data, "relations", path)
    for key in RELATIONS:
        ids = relations.get(key, [])
        check(isinstance(ids, list) and all(map(identifier, ids)),
              path, "relations." + key)
    for slot, child in table(data, "children", path).items():
        key = "children." + slot
        check(name(slot) and isinstance(child, dict), path, key)
        if "git" in child:
            check(isinstance(child["git"], str), path, key + ".git")
        if "branch" in child:
            check(branch(child["branch"]), path, key + ".branch")
    for ident, entry in table(data, "archive", path).items():
        key = "archive." + ident
        check(identifier(ident) and isinstance(entry, dict), path, key)
        check(nonempty(entry.get("title")), path, key + ".title")
        check(https(entry.get("url")), path, key + ".url")
    preservation = table(data, "preservation", path)
    if "status" in preservation:
        check(preservation["status"] in PRESERVATION,
              path, "preservation.status")
    return data
