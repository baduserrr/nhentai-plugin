#!/usr/bin/env python3
"""Build the installable plugin zip into dist/.

    python build.py                 build
    python build.py --tag v2.0.0    build, and fail if the tag and version differ
"""
import argparse
import ast
import pathlib
import re
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
FILES = ('__init__.py', 'LICENSE')


def plugin_version():
    tree = ast.parse((ROOT / '__init__.py').read_text(encoding='utf-8'))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'version':
            return '.'.join(map(str, ast.literal_eval(node.value)))
    sys.exit('No version found in __init__.py')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag', help='git tag to check, e.g. v2.0.0 or v2.0.0-alpha')
    args = parser.parse_args()
    version = plugin_version()
    if args.tag and not re.fullmatch(r'v%s(-[\w.]+)?' % re.escape(version), args.tag):
        sys.exit('Tag %s does not match plugin version %s' % (args.tag, version))

    target = ROOT / 'dist' / ('nhentai-plugin-%s.zip' % (args.tag or 'v' + version))
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(ROOT / name, name)
    print(target)


if __name__ == '__main__':
    main()
