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


"""Resolve each independent checkout through its recorded parent, if any."""

from .files import directory
from .history import original
from .marker import config, name


def settings_file(path, file):
    folder = path / "etc"
    directory(folder)
    return folder / file


def own_branch(path):
    for file in ("local.toml", "config.toml"):
        origin = settings_file(path, file)
        data = config(origin)
        if "branch" in data:
            return data["branch"], origin
    return "main", "built-in"


def parent_path(path, read):
    """Return the enrolled parent, allowing one named child container."""
    if name(path.name):
        for up in list(path.parents)[:2]:
            parent = read(up)
            if parent and up / parent["children_path"] == path.parent:
                return up
    return None


def working_paths(path, read, active):
    paths = [path]
    while path != active:
        if (path / ".git").is_file():
            path = original(path)
        path = parent_path(path, read)
        if not path:
            break
        paths.append(path)
    return paths
