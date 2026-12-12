# Sheet interactions

Stars and comments on sheets, including audience, assignment and resolution checks. [documents.py](documents.py) also provides the editor, draft preview and public reader. See the [native note contract](../../documentation/reference/python.md#native-note-contract) for requests and permissions.

Native `.note` documents use the vendored `internal/note_editor` package shared with [Python-Nath/note-editor](https://github.com/Python-Nath/note-editor). The editor page loads the package's browser editor through the NoteShare+ adapter in `static/note_editor.js`; the adapter supplies course selection, translated labels, authenticated preview/highlighting, and revision-checked saves. The web app remains responsible for authorization and storage.

To update the integration, review an upstream release tag or full commit SHA, then run `python scripts/sync_note_editor.py --ref v1.1.8`. The script synchronizes the Python package and browser assets and prints the resolved commit. Run `python tests/test_flows.py` and `python -m unittest tests.test_note_editor_formatting` before committing the package and static assets together. The renderer allows only bounded inline formatting values and sanitized images; the application sets the required inline-style CSP exception only on note editing and reading pages.
