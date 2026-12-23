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


"""Preview a schedule and simulate its lifecycle in an explicit test area.

No operation registers a login service or edits a Git hook. Event policies
are recorded in the simulated job so a test launcher can deliver events.
"""

import hashlib
import json
import os
import subprocess
import sys
from importlib.resources import files
from zipfile import ZIP_DEFLATED, ZipFile

from .checkpoint import original_root
from .files import Error, absolute, directory, regular, vacant
from .marker import settings
from .schedule import initialize, load, save, tick


def job_for(scope, args):
    values = scope.settings.copy()
    for key in ("daily_at", "min_seconds"):
        if getattr(args, key) is not None:
            values[key] = getattr(args, key)
    settings({key: values[key] for key in ("daily_at", "min_seconds")},
             "macos")
    records = scope.publication()
    repos = {str(r.path): r.branch for r in records.rows.values()
             if r.path == r.tree.root}
    return dict(root=str(scope.path), python=sys.executable,
                min_seconds=values["min_seconds"], daily_at=values["daily_at"],
                review_limit=values["review_limit"], repositories=repos,
                poll_seconds=15)


def report(job):
    print("Interpreter:", job["python"])
    print("Poll every 15 seconds, delay", job["min_seconds"],
          "seconds, daily at", job["daily_at"])
    for root, branch in job["repositories"].items():
        print(root, "branch", branch)


def job_path(root):
    site = os.environ.get("STEWARD_SIMULATION")
    if not site:
        raise Error("For simulation set STEWARD_SIMULATION "
                    "to a private test directory outside the workspace")
    site = absolute(site)
    if site.is_relative_to(root):
        raise Error(f"{site}: use a separate simulation directory")
    name = hashlib.sha256(os.fsencode(root)).hexdigest()
    return site / name


def snapshot(path):
    """Freeze the simulated publisher's imports without a command entry point."""
    package = files("steward")
    with ZipFile(path, "x", compression=ZIP_DEFLATED) as archive:
        for prefix, folder in (("steward/", package),
                               ("steward/data/", package.joinpath("data"))):
            for file in folder.iterdir():
                if file.name.endswith((".py", ".html", ".md")):
                    archive.writestr(prefix + file.name, file.read_bytes())


def publish(job, command):
    if job["python"] != sys.executable:
        raise Error("Run the job with its original interpreter or reinstall")
    code = """import sys, json
sys.path.insert(0, sys.argv[1])
from steward.files import Error
from steward.schedule import publish
try:
    publish(json.load(sys.stdin))
except (Error, OSError) as error:
    sys.exit(str(error))
"""
    args = [sys.executable, "-I", "-S", "-c", code, str(command)]
    if subprocess.run(args, input=json.dumps(job).encode()).returncode:
        raise Error(f"{command}: publication failed, retry on the next tick")


def manage(scope, args):
    original_root(scope)
    action = args.action
    if action == "preview":
        report(job_for(scope, args))
        return
    folder = job_path(scope.path)
    owner = folder / "owner"
    manifest = folder / "job.json"
    command = folder / "publisher.pyz"
    state = folder / "state.json"
    log = folder / "publisher.log"
    print("Simulated job:", manifest)
    print("Log:", log)
    identity = {"steward_simulation": 1, "root": str(scope.path)}
    if directory(folder):
        if load(owner) != identity:
            raise Error(f"{folder}: leave unverified directory alone")
    elif action != "install":
        raise Error(f"{folder}: no simulated installation")
    if action == "install":
        job = job_for(scope, args)
        for path in (manifest, command, state):
            vacant(path)
        regular(log, single=True)
        if not folder.exists():
            folder.mkdir(parents=True)
            save(owner, identity)
        snapshot(command)
        job["snapshot"] = hashlib.sha256(command.read_bytes()).hexdigest()
        initialize(state, job)
        save(manifest, job)
        report(job)
        return
    if not manifest.exists() and action == "status":
        print("Not installed")
        return
    job = load(manifest)
    if job.get("root") != str(scope.path):
        raise Error(f"{folder}: verify job ownership")
    if action == "status":
        report(job)
        return
    if not regular(command, single=True):
        raise Error(f"{folder}: missing publisher")
    if hashlib.sha256(command.read_bytes()).hexdigest() != job["snapshot"]:
        raise Error(f"{folder}: preserve changed publisher")
    regular(state, single=True)
    if action == "hooks":
        current = job_for(scope, args)["repositories"]
        root = job["root"]
        if job["repositories"][root] != current[root]:
            raise Error(f"{root}: reinstall to change the root branch")
        job["repositories"] = current
        save(manifest, job)
        report(job)
    elif action == "uninstall":
        manifest.unlink()
        state.unlink(missing_ok=True)
        command.unlink()
        print("Removed simulated job. Retained any log.")
    elif action == "tick":
        tick(state, job, lambda: publish(job, command))
