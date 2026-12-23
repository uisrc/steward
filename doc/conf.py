# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import os
from pathlib import Path
import re
import subprocess
import sys

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = 'Steward'
copyright = '2026, Chi-kwan Chan'
author = 'Chi-kwan Chan'
launcher = Path(__file__).resolve().parents[1] / 'bin/steward'
release = subprocess.check_output(
    [sys.executable, '-I', '-S', str(launcher), '--version'], text=True,
).strip().removeprefix('steward ')

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    'myst_parser',
]

templates_path = ['_templates']
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']

myst_heading_anchors = 3

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = 'alabaster'


def command_reference(app, docname, source):
    """Use the checkout's help even if another Steward is installed."""
    if docname != 'commands':
        return

    root = Path(app.srcdir).parent
    app.env.note_dependency(str(launcher))
    app.env.note_dependency(str(root / 'mod/steward/cli.py'))

    def help_text(*args):
        return subprocess.check_output(
            [sys.executable, '-I', '-S', str(launcher), *args, '--help'],
            cwd=root, text=True,
            env=dict(os.environ, COLUMNS='200', NO_COLOR='1',
                     LC_ALL='C', LANGUAGE='C'),
        ).strip()

    overview = help_text()
    usage, _, rest = overview.partition('{')
    names = rest.partition('}')[0]
    summaries = dict(re.findall(r'^    ([\w-]+) +(.+)$', overview, re.M))
    if not names or names.split(',') != list(summaries):
        raise ValueError('Cannot match commands to their help in steward --help')

    rows = [f'```text\n{usage}COMMAND ...\n```\n',
            '| Command | Purpose |', '| --- | --- |']
    for name, summary in summaries.items():
        line = help_text(name).split('\n\n', 1)[0].removeprefix('usage: ')
        line = ' '.join(line.split()).replace('|', r'\|')
        rows.append(f'| `{line}` | {summary} |')
    source[0] += '\n' + '\n'.join(rows) + '\n'


def setup(app):
    app.connect('source-read', command_reference)
