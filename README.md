# nhentai Metadata Plugin for Calibre

A Calibre metadata source that fills in book details from nhentai.net. **18+ only.**

> Disclaimer: Since version 2.0 this plugin is now an AI slop, created using Claude AI. It has not had an
> independent security review. Use it at your own risk.

This project is not affiliated with or endorsed by nhentai.net or Calibre. It
downloads metadata only, not pages or covers. You are responsible for following
the site's terms and the law where you live. Galleries tagged `lolicon` or
`shotacon` are always skipped, as are galleries whose tags cannot be read.

## Features

- Look up by gallery ID or by title
- Title, authors, group (as publisher), upload date, tags and languages
- Clickable `nhentai` identifier in Calibre
- Optional API key and result limit

## Install

1. Download `nhentai-plugin-vX.Y.Z.zip` from Releases. Do not unzip it.
2. Calibre: Preferences, Plugins, Load plugin from file, pick the zip.
3. Restart Calibre.
4. Preferences, Metadata download: tick **nhentai.net**.

Needs Calibre 5.0 or newer.

## Use

Select a book, then Edit metadata, Download metadata. For an exact match, add
`nhentai:123456` to the book's **Ids** field first.

## Settings

Preferences, Plugins, Metadata source, nhentai.net, Customize.

| Setting | Default | Meaning |
|---|---|---|
| Maximum results | `5` | Galleries fetched per title search (1 to 10) |
| API key | empty | Only needed if you get rate limited |
| Also block these tags | empty | Comma separated, added to the built-in blocks |

## Development

    python -m unittest discover -s tests -v
    python build.py

On Windows, `debug.ps1` builds, reinstalls and opens Calibre in debug mode.

## Release

Set `version` in `__init__.py`, commit, then:

    git tag v2.1.0
    git push origin main v2.1.0

GitHub Actions tests, builds and publishes the release. A tag with a suffix,
such as `v2.0.0-alpha`, becomes a pre-release.

## License

MIT, see [LICENSE](LICENSE).
