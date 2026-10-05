# Repository synchronization

This project is maintained in two Git repositories:

- `origin`: ChatGPT Sites source and deployment repository.
- `github`: external mirror at `https://github.com/eljja/dtox_engineering.git`.

For every completed project change:

1. Run the relevant tests and build validation.
2. Commit the exact tested source state on `main`.
3. Push the commit to `origin/main` for Sites source management.
4. Mirror the same file tree and commit message to `eljja/dtox_engineering` on GitHub `main`.
5. Verify both remote branches contain the delivered source state before reporting completion.

Do not force-push either `main` branch unless the user explicitly requests history replacement. If the two remotes have different commit SHAs because the GitHub API recreated a commit, compare the resulting trees and file contents rather than assuming the SHA values must match.
