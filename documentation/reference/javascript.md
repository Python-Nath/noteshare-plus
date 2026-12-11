# JavaScript reference

The application uses plain browser scripts. [base.html](../../templates/base.html) loads [common.js](../../static/common.js) before page-specific scripts. Controllers run after the DOM is available. The localized interface dictionary is read from an embedded JSON block.

## Shared runtime

| Function family | Responsibility |
| --- | --- |
| Translation and data | `tr` resolves interface labels. `readJson` reads an embedded JSON element without evaluating it |
| HTTP | `readCookie` reads the CSRF value and `api` calls the endpoint with same-origin credentials. Writes include the CSRF header. JSON and multipart bodies have separate paths. Callers receive `ok`, `status` and `data` even for network failures |
| Feedback | `showStatus` updates a page’s status element. Comment actions can use a localized inline status |
| Navigation | `renderNavigation` reads the current account, builds available links and dispatches `compte-connu`. The destination helpers restrict automatic redirects to a suitable workspace |
| Cards | `buildSheetCard` renders metadata and actions. The download and star actions are visible next to the course and author details. Comments, reporting and any permitted staff actions occupy the second action row. The comments panel expands below its sheet. User strings are assigned as text |
| Search | `mountSheetSearch` collects filters, debounces typing, keeps a request counter to discard late responses and switches between the search and default result regions |
| Courses | `mountCourseSelector` loads subjects, classes and specializations in sequence. It keeps a valid last course for the browser session and reports selection changes to the caller |
| Shared forms | The `data-api-form` handler serializes inputs, prevents double submission, displays API messages and follows an authorized redirect returned by the route |

[mobile.js](../../static/mobile.js) loads after it on every page. It toggles the phone header menu and the sheet filters, and copies table column titles into `data-label` attributes, re-running when page scripts rebuild a table.

## Page controllers

| Script | Flow |
| --- | --- |
| [home.js](../../static/home.js) | Fetches `/info/top-sheets` before a complete course is selected. Course selection switches to the course endpoint. Text filters temporarily reveal the search results region. Publication posts multipart data and refreshes the list on success |
| [staff.js](../../static/staff.js) | Loads course lists, reuses search and cards, and builds staff actions using the route prefix supplied by HTML |
| [accounts.js](../../static/accounts.js) | Loads and filters account rows, renders role/ban badges and submits authorized role changes. The row action menu uses `details` and a native `select` |
| [workspace.js](../../static/workspace.js) | Renders the personal upload and download lists from embedded data |
| [edit_sheet.js](../../static/edit_sheet.js) | Initializes a sheet form, posts edits and handles the save/return URLs |
| [note_editor.js](../../static/note_editor.js) | Inserts, reorders, resizes and removes blocks. Applies visible formatting in the text zones, inserts pasted text without formatting from the clipboard and serializes the supported formatting to Markdown. Prepares local pictures on a canvas, calls the shared preview API and sends the current revision when saving |
| [sheet_viewer.js](../../static/sheet_viewer.js) | Sets raster zoom, resets horizontal scroll and reports an unavailable image. PDF navigation uses normal page links and a GET form |
| [setup.js](../../static/setup.js) | Clones account rows from `template`, removes added rows and limits the initial form to twenty accounts |
| [appearance.js](../../static/appearance.js) | Previews theme radio selections and saves the chosen theme |
| [cookies.js](../../static/cookies.js) | Restores the cookie notice when requested from the cookie page |
| [audit.js](../../static/audit.js) and [personal_audit.js](../../static/personal_audit.js) | Render global and account-specific metrics, with refresh and controls appropriate to each view |
| [charts.js](../../static/charts.js) | Builds DOM bars, SVG rings and readable legends for audits |
| [Login](../../internal/auth/static/login.js), [password](../../internal/auth/static/change-password.js) and [logout](../../internal/auth/static/logout.js) | Submit authentication forms and handle account transitions and error status |

The [JavaScript inventory](inventory.md#javascript) links to every named function declaration, including nested declarations. Anonymous DOM and Promise callbacks are described above by their owning script. Document-viewer scripts are separate from the application and read the generated reference without calling the site API.
