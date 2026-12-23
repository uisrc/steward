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


"""Restrict retrieval to sources the owner has explicitly approved."""

import re
from urllib.parse import urlsplit

from .files import Error
from .history import git
from .marker import https


def remote(value):
    if https(value):
        return True
    if not value.isprintable() or " " in value or "\\" in value:
        return False
    if value.startswith("ssh://"):
        try:
            url = urlsplit(value)
            return (url.hostname and not url.hostname.startswith("-")
                    and url.path and not url.password and url.port != 0)
        except ValueError:
            return False
    return re.fullmatch(r"[\w.]+@[\w.][\w.-]*:.+", value)


def clone(source, dest, branch=None, pin=None):
    """Populate a new staging directory without touching an existing index."""
    options = ["clone", "--no-local", "--no-recurse-submodules"]
    if pin:
        options.append("--no-checkout")
    elif branch:
        options += ["--branch", branch]
    if not source.startswith("/") and not remote(source):
        raise Error(f"Approve an absolute path, HTTPS or Git SSH: {source}")
    git(dest.parent, *options, "--", source, dest.name, retrieve=True)
    if pin:
        git(dest, "checkout", "--detach", pin)
