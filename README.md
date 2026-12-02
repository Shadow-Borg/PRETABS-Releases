# PRETABS-Releases
Public PRETABS Licensed installer for Windows. Installer downloads only; no application source code.

## Website download manifest

`latest-download.json` contains only the newest published release and its single
`PRETABS-Essential-Licensed-<version>-Setup.exe` asset. Published prereleases are
included. Drafts, unlicensed installers, release authors and unrelated metadata
are excluded. The website can read this small public file without querying the
GitHub REST API for every visitor.

The **Publish download manifest** workflow runs when a release is published or
edited, including prereleases. It also supports **Run workflow** in Actions.
It authenticates with the workflow's temporary `GITHUB_TOKEN`, uses only
`contents: write`, and commits only the validated manifest to `main`.

Upload the licensed installer before publishing whenever possible. The workflow
retries for up to 100 seconds if publication happens before the upload finishes.
Asset uploads alone are not relied upon to trigger a release event: after a later
upload, edit the published release or run the workflow manually. A failed
validation leaves the existing manifest unchanged and fails the workflow;
review the Actions result after each release. There is no scheduled polling.

For a local refresh from authenticated GitHub CLI metadata:

```sh
gh api --paginate --slurp 'repos/Shadow-Borg/PRETABS-Releases/releases?per_page=100' > releases.json
python3 scripts/publish_manifest.py --repository Shadow-Borg/PRETABS-Releases --input releases.json
python3 -m unittest discover -s scripts -p 'test_*.py' -v
```

Do not commit the temporary `releases.json` response. The script writes the
manifest only after schema, filename, upload state and public URL validation.
