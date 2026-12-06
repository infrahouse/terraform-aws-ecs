# Lambda Dependencies

The ECR image tagger Lambda in this directory installs its Python dependencies from a lock,
`requirements.txt`, so that a module version always builds the same zip. Its direct requirements live in
`requirements.in`. To change the dependencies:

1. Edit `requirements.in`.
2. Regenerate the lock from inside this directory with the command in the lock's header.
   It needs [uv](https://docs.astral.sh/uv/). From the repository root:

   ```bash
   cd assets/ecr_image_tagger
   uv pip compile requirements.in --python-version=3.12 --generate-hashes --output-file=requirements.txt
   ```

   uv keeps the versions already pinned. To move a pin to its latest version, add
   `--upgrade-package <name>` (or `--upgrade` for all); uv leaves both out of the header.
3. Commit both files.

Never edit `requirements.txt` by hand. Every pin carries hashes, and pip installs the lock in hash-checking
mode. Keep the header's command spelled as it is: Renovate's pip-compile manager re-runs it. Renovate refuses
options outside its allowlist (`--python-platform` among them), takes an option's value only after `=`
(`--python-version=3.12`, not `--python-version 3.12`), and knows `--output-file` but not `-o`.

The lock is resolved for the Python the Lambda runs. `--python-version` in the command must match
`python_version` in [`ecr_image_tagger.tf`](../../ecr_image_tagger.tf); change both together, along with
`LOCK_COMMAND` in [`tests/test_ecr_image_tagger_lock.py`](../../tests/test_ecr_image_tagger_lock.py). That test
checks the two match, that the header's command is exactly `LOCK_COMMAND`, and that every requirement is pinned
to an exact version with hashes. It needs no AWS. From the repository root:

```bash
pytest tests/test_ecr_image_tagger_lock.py
```
