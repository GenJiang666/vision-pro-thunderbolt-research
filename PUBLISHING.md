# Publishing this repository

This directory is a standalone source package. Use its contents as the root of a new GitHub repository; the surrounding research workspace is not part of this publication.

## Prepare the GitHub repository

Suggested name: `vision-pro-thunderbolt-research`

Suggested description:

> Original first-generation Apple Vision Pro Developer Strap: Thunderbolt IP on stock visionOS, measured results, reproducible tools, and a Mac folder-sharing utility.

Suggested topics: `vision-pro`, `visionos`, `thunderbolt`, `networking`, `file-transfer`, `macos`, `python`, `swiftui`.

The source is licensed under MIT. The package includes selected redacted evidence; raw device dumps, credentials, host keys, private media, and application business code are excluded. Generated runtime logs and native build products are ignored by Git. Inspect any new files you add before publishing them.

Run the documented checks from the repository root:

```sh
python3 lan-file-share/tests/test_server.py
python3 tests/test_stock_server.py
python3 scripts/validate_publication.py
```

To initialize and publish with GitHub CLI, run these commands **inside a separate copy of this directory**, after choosing your GitHub owner and repository name:

```sh
git init -b main
git add .
git commit -m "Publish Vision Pro Thunderbolt IP case study and tools"
gh repo create YOUR-HANDLE/vision-pro-thunderbolt-research --public --source=. --remote=origin --push
```

Alternatively, create a repository in GitHub's web interface and upload the files from this directory. Preserve the directory structure so images and relative documentation links work.

## Share the research

1. Replace `YOUR-HANDLE` and the repository name in [the X drafts](social/X_POSTS.md), [the launch copy](social/LAUNCH_COPY.md), and `social/x-posts.json` with the published URL.
2. Use the recommended single post or the numbered thread. Each X draft fits the standard 280-character limit with URLs counted as 23 characters. Re-run the validator if you edit the wording. See X's [post limits](https://help.x.com/en/using-x/how-to-post) and [link-length rule](https://help.x.com/en/using-x/how-to-post-a-link).
3. Attach [the results card](assets/results-card.png). It is a summary graphic, not a screenshot or additional measurement. Use the supplied alt text in the social copy.
4. Keep the qualifiers near the numbers: the stock-device 9.1 Gbps figure is a short receive-and-discard test; the long stock-device transfer is 342 MB/s based on server timing. The verified 1,065 MB/s SSH write belongs to a separate, already-jailbroken headset.

For independent reports, link the [replication template](docs/REPLICATION_TEMPLATE.md). Capture the exact hardware, cable, OS build, route, payload, timing boundary, and verification method.

## Build a source archive

```sh
python3 scripts/package_source.py --output ../vision-pro-thunderbolt-research.zip
```

The archive uses an explicit source-file allowlist. It excludes generated applications, caches, runtime logs, verification output, and media. A native app built locally is ad-hoc signed and depends on an installed Python 3 runtime; it is not a notarized standalone release.
