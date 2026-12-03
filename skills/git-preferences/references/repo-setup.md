# Repo Setup

## Default Branch Naming

Set default branch to `master` (not `main`) unless asked otherwise.

## .gitignore

- Check which languages & tools are being used and concat their .gitignore templates from https://github.com/github/gitignore
- Add `.worktrees`, `.claude`, and `.agents` to `.gitignore`

## Remote settings

- use `gh` cli to configure branches to auto-delete after merge
- configure squash merge as default
- ask the user if they want to enable branch protections for `master`
