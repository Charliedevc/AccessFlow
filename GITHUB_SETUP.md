# Publish AccessFlow to GitHub

## Repository settings

- Repository name: `accessflow`
- Description: `Enterprise identity-lifecycle and access-governance automation platform.`
- Visibility: Public
- License: MIT

Suggested topics:

```text
identity-access-management iam identity-governance fastapi react postgresql rbac audit-trail access-control docker pytest grc
```

## Upload from the command line

After extracting the project:

```bash
cd accessflow
git init
git branch -M main
git add .
git commit -m "Build AccessFlow identity governance platform"
git remote add origin https://github.com/Charliedevc/accessflow.git
git push -u origin main
```

Create the empty GitHub repository before running the final two commands. Do not initialize the remote repository with another README because this project already includes one.

## Recommended first GitHub actions

1. Confirm the **AccessFlow CI** workflow passes.
2. Add the repository topics listed above.
3. Pin the repository to your profile.
4. Add the dashboard image as the social preview under repository settings.
5. Protect `main` and require the backend and frontend CI jobs before merge.

## Suggested LinkedIn / portfolio description

Built AccessFlow, a full-stack identity lifecycle and access-governance platform using FastAPI, PostgreSQL, React, Docker, pytest, and GitHub Actions. Implemented joiner/mover/leaver workflows, RBAC, manager approvals, temporary access expiration, quarterly certifications, segregation-of-duties controls, mock Microsoft Entra and ServiceNow integrations, and a tamper-evident audit trail.
