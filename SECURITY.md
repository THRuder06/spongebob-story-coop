# Security and privacy

There is currently no supported public runtime release or stable version receiving security maintenance. This experimental project should not be treated as production-safe software.

Do not post authentication material, Steam identities, lobby tickets, personal paths, saves, ETL traces or crash dumps in public issues. System-wide traces may contain private data unrelated to the game. A `.gitignore` rule is only an accidental-staging safeguard; it does not sanitize content or remove already tracked files.

No dedicated confidential reporting channel is advertised here. For a sensitive finding, request a private reporting channel from the maintainer without including the vulnerability details or private evidence in the initial public message. Do not assume an issue or an attachment is private.

Never bypass Steam authentication, DRM or another lobby's access controls. Development testing must preserve original files and saves and use the approved isolated environment. Download dependencies only from their official sources and verify pinned artifacts before use.
