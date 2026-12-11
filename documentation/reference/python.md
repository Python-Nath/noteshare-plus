# Python and Flask

[app.py](../../app.py) exposes the Flask application used by Gunicorn, Flask CLI and the packaged launcher. `create_app()` reads environment settings, resolves the storage directory, loads a signing key, initializes SQLAlchemy and JWT, creates or migrates SQLite tables, seeds the course catalog and registers blueprints.

## Request lifecycle

1. Flask selects a route by HTTP method and path. Before protected views run, the site gate checks whether the site is paused and the password gate checks whether the account is still using its initial password.
2. JWT validates the session token and matches the CSRF cookie on writes. The active user and role are read from the database, and a suspended account or revoked JTI invalidates the session.
3. The route validates its inputs and calls a service. Mutations validate ownership or role hierarchy before writing. Transactions are committed by the route or the service responsible for the complete operation.
4. A page response renders Jinja with the active language, theme and account context. A JSON response returns public fields that the active role can read. The response hook adds framing, sniffing and referrer protections.

## Blueprints and entry points

| Module | Operations |
| --- | --- |
| [Authentication](../../internal/auth/routes.py) | Sign-in, sign-out, session identity, password, language and theme settings. Failed attempts are counted by username across workers |
| [Public catalog](../../internal/info/routes.py) | Subjects, classes, specializations, course sheets, search and the public top-sheets response. The default list contains at most twelve sheets, ordered by descending star count and then title and ID |
| [Personal workspace](../../internal/users/routes.py) | Uploaded and downloaded sheets, owner-only edit and removal of the user’s sheets, personal audit |
| [Sheet interactions](../../internal/sheets/routes.py) | Stars, comment creation, audience checks, exclusive claims, validation and removal |
| [Native documents and reader](../../internal/sheets/documents.py) | Author-only editor and save routes, authenticated draft preview, public reader and raster preview |
| [Administration](../../internal/admin/routes.py) | Account creation, editing, temporary password resets, role changes and suspensions, plus document moderation |
| [Moderation](../../internal/moderator/routes.py) | Sheet editing and removal and actions on student accounts |
| [Owner audit](../../internal/owner/routes.py) | Site metrics, sessions, suspension and redeployment requests |
| [Owner settings](../../internal/owner/configuration.py) | Initial configuration, batch account creation and disk thresholds. A duplicate aborts the whole initial batch |
| [Community](../../internal/community/routes.py) | Reports on users and sheets, messages, warnings and moderation decisions |
| [Technical reports](../../internal/contact/routes.py) | Validates report fields and optional PNG, JPEG or WebP uploads. The owner alone can view private technical reports and images |
| [Legal](../../internal/legal/routes.py) | Public legal, privacy, cookie and license pages |
| [Application routes](../../app.py) | Home, document uploads and public attachment delivery |

## Shared services and storage

- [Access](../../internal/utils/access.py), [HTTP](../../internal/utils/http.py), [security](../../internal/utils/security.py) and [presence](../../internal/utils/presence.py) enforce view access, safe redirects, file validation, session tracking and revocation.
- [Catalog](../../internal/utils/catalog.py), [files](../../internal/utils/files.py), [search](../../internal/utils/search.py) and [stars](../../internal/utils/stars.py) handle the sheet lifecycle. The home ranking selects metadata in SQL without loading document blobs, then annotates only those results with public counts and the signed-in account’s own star.
- [Native note validation](../../internal/utils/notes.py) keeps versioned JSON portable and limits the request, block count, text length, and image dimensions. Pillow re-encodes embedded raster images to WebP and removes metadata.
- [File preview rendering](../../internal/utils/previews.py) uses Markdown-It with raw HTML disabled, Pygments for escaped syntax-highlighted code, PDFium for PDF page pixels, and bounded XML reads for modern Office formats. It does not retrieve images referenced in Markdown or follow document relationships. An unsupported or unparseable file keeps its attachment link.
- [Comments](../../internal/utils/comments.py) enforce audiences and assign a handler atomically. Removing a followed comment requires the required sheet edit.
- [Site settings](../../internal/utils/site_config.py), [site gate](../../internal/utils/site_gate.py) and [updates](../../internal/utils/updates.py) persist the owner’s preferences and requests for the host service.
- [Appearance](../../internal/utils/appearance.py), [translations](../../internal/utils/i18n.py) and [public profiles](../../internal/utils/users.py) shape data rendered in the browser.
- [Site audit](../../internal/utils/audit.py) and [personal audit](../../internal/utils/personal_audit.py) aggregate metrics. The personal report limits data to the current account and its visible comments.

[Models](../../internal/database/model.py) define the SQLite tables. Documents live in the same table as their sheet metadata, with the binary column deferred unless needed. The catalog starts from [courses.json](../../internal/database/courses.json). The [migration tools](../../internal/database/migration.py) can seed an owner or import an older installation. The deployment guide explains backup and migration order.

## Native note contract

| Route | Request and result |
| --- | --- |
| `GET /fiches/creer` | Signed-in editor. An optional `matiere`, `classe`, and `specialite` query string selects the initial course |
| `POST /fiches/creer` | CSRF-protected JSON with `title`, `desc`, the three course keys, and `document`. Returns the published sheet metadata |
| `GET /fiches/<id>/editeur` | The native editor and current revision for the account in `Sheet.owner_id` |
| `POST /fiches/<id>/editeur` | Same JSON fields as creation plus `revision`. Returns HTTP 409 if another save has changed the revision |
| `POST /fiches/brouillon/apercu` | Authenticated and CSRF-protected renderer for an unsaved `document`. Returns an HTML fragment produced by the same template as the reader |
| `GET /fiches/<id>/lire` | Public HTML. The optional `page` query parameter selects a PDF page |
| `GET /fiches/<id>/apercu-image` | Public, safe pixels from a whitelisted raster file or one PDF page. Original bytes still go through `/download/…` |

A native document has `version: 1` and an ordered `blocks` array. Every block has `type`, `text`, and a `width` of `full` or `half`. Image blocks also have a WebP data URL, and code blocks have a Pygments language alias. The document is stored in `Sheet.body` and exported with a `.note` filename. No schema migration is required. The revision is stored in sheet metadata and compared in the same SQL update that saves the document. The staff metadata editor retains moderation actions and cannot replace a native note’s body.

The [Python inventory](inventory.md#python) lists each named definition with its source line, signature, docstring, decorators, observed calls, fields and return locations. Read the actual branches when changing a contract.
