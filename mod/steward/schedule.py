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


"""Batch publication events without invoking Git on idle ticks."""

import json
import time
from datetime import datetime, timedelta
from pathlib import Path

from .files import Error, info, regular, replace


def sample(repositories):
    values = {}
    for root in repositories:
        path = Path(root) / ".git/steward-event"
        entry = info(path)
        values[root] = entry.st_mtime_ns if entry else None
    return values


def save(path, data):
    regular(path, single=True)
    replace({path: (json.dumps(data, indent=2) + "\n").encode()})


def load(path):
    if not regular(path, single=True):
        raise Error(f"{path}: restore schedule metadata")
    try:
        return json.loads(path.read_bytes())
    except ValueError as e:
        raise Error(f"{path}: check schedule metadata") from e


def initialize(path, job):
    save(path, dict(last=time.time(), deadline=None,
                    acknowledged=sample(job["repositories"])))


def tick(path, job, publish, *, now=None):
    """Acknowledge the sample that preceded a successful publication."""
    now = time.time() if now is None else now
    state = load(path)
    signals = sample(job["repositories"])
    if signals != state["acknowledged"] and state["deadline"] is None:
        state["deadline"] = now + job["min_seconds"]
        save(path, state)
    hour, minute = map(int, job["daily_at"].split(":"))
    today = datetime.fromtimestamp(now)
    due = today.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if due > today:
        due -= timedelta(days=1)
    daily = state["last"] < due.timestamp()
    if not daily and (state["deadline"] is None or now < state["deadline"]):
        return False
    publish()
    save(path, dict(last=now, deadline=None, acknowledged=signals))
    return True


def publish(job):
    """Use the approved root branch and review limit in the frozen command."""
    from .core import Records
    from .history import History
    from .review import build, prompt, public

    root = Path(job["root"])
    branch = job["repositories"][str(root)]
    history = History()
    records = Records()
    records.visit(root, history.tree(root, branch), branch, history)
    rows, profile = public(records, root)
    build(root, rows, profile, prompt(job["review_limit"]))


def signal(job, checkout, branch):
    """Simulate the post-commit decision in a disposable original checkout."""
    if branch and job["repositories"].get(str(checkout)) == branch:
        event = checkout / ".git/steward-event"
        regular(event, single=True)
        event.touch()
