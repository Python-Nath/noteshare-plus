# HTML and Jinja

[base.html](../../templates/base.html) provides a skip link, shared navigation with its phone menu button, `main#contenu`, locale and theme attributes, the footer and cookie notice. Pages supply their title, content and script blocks. A page may also set the main element’s attributes. Public and staff catalog pages use that block to share the wider desktop layout.

| Screen | Templates and client contract |
| --- | --- |
| Home and publishing | [index.html](../../templates/index.html) loads the course, search, result and publication interfaces. A complete course is required for publishing |
| Catalog controls | [sheet_filters.html](../../templates/sheet_filters.html) declares the search controls and the course selector mount. [sheet_results.html](../../templates/sheet_results.html) provides separate regions for default/course sheets and search results |
| Student dashboard | [user_dashboard.html](../../templates/user_dashboard.html) provides upload/download lists and an embedded JSON data block |
| Staff dashboard | [staff_dashboard.html](../../templates/staff_dashboard.html) shares catalog components and supplies a route prefix for authorized edits and removals |
| Notes without an owner | [orphan_sheets.html](../../templates/orphan_sheets.html) lists them with assign, edit and delete actions. [staff_tabs.html](../../templates/staff_tabs.html) provides the tabs shared with the staff dashboard |
| Account list and editor | [accounts.html](../../templates/accounts.html) supplies the search and account table, filled by JavaScript. [account_form.html](../../templates/account_form.html) adapts required fields for creation and editing |
| Attachment and metadata editor | [edit_sheet.html](../../templates/edit_sheet.html) declares title, description, optional replacement file and save/return URLs |
| Native note editor | [note_editor.html](../../templates/note_editor.html) provides course details, the block toolbar, editing and preview sections, and an embedded JSON document and revision |
| Public reader | [sheet_viewer.html](../../templates/sheet_viewer.html) renders the available format. [note_blocks.html](../../templates/note_blocks.html) renders native blocks in both viewer and draft preview. [reader_table.html](../../templates/reader_table.html) wraps tables in a focusable scrolling region |
| Initial setup | [site_configuration.html](../../templates/site_configuration.html) groups appearance, disk thresholds and accounts. [setup_account.html](../../templates/setup_account.html) is both the first row and the reusable row template |
| Preferences | [settings.html](../../templates/settings.html) provides a language form and a separate theme preview and save form |
| Technical reports | [contact.html](../../templates/contact.html) submits title, description, priority and optional capture. [issue_reports.html](../../templates/issue_reports.html) renders the private report list |
| Community | [report_account.html](../../templates/report_account.html), [community_moderation.html](../../templates/community_moderation.html) and [notifications.html](../../templates/notifications.html) cover reports, staff actions and the inbox |
| Audit and disk usage | [audit.html](../../templates/audit.html), [personal_audit.html](../../templates/personal_audit.html) and [storage.html](../../templates/storage.html) expose regions for lists, charts, tabs, meters and tables |
| Account access | [Login](../../internal/auth/login/login.html), [password](../../internal/auth/change-password/change-password.html) and [logout](../../internal/auth/logout/logout.html) use dedicated controllers |
| Special and legal pages | [Error](../../templates/error.html), [suspension](../../templates/suspended.html), and [legal templates](../../templates/legal) display short single-column content |

## Template and form conventions

- Use `tr(...)` for product copy and `tojson` for JSON data consumed by JavaScript. Translated labels and stored keys serve different purposes.
- `data-api-form` attaches the shared form handler. Account creation, reporting and site setup use it. Login, publication and sheet editing have dedicated handlers.
- Keep field names aligned with the route that reads them. Initial account rows repeat `username`, `password` and `role`. The server validates the lists together.
- Each control has a label. Instructions for a specific field use `aria-describedby`. Dynamic notifications use a status region. Keep real `select`, `button`, `a` and `details` elements for native semantics.
- Responsive tables wrap in an independently scrollable region. Messages use semantic `time`, and disk usage uses `meter` with its warning and critical thresholds.

The [template inventory](inventory.md#html-and-jinja) lists Jinja blocks, fixed DOM IDs and script references by file.
