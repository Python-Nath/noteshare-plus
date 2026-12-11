# CSS system

[static/style.css](../../static/style.css) is the base style sheet for the application. [static/mobile.css](../../static/mobile.css) adds the phone layout and is linked with `media="screen and (max-width: 45.99rem)"`, so desktop and landscape screens of 46 rem and wider use only the base sheet. The documentation viewer has its own layout.

## Theme tokens

The base palette is Paper. Azur and Night override the same tokens on `data-theme`. Night also uses the dark native color scheme. Small theme previews scope their palette to the preview.

| Token family | Purpose |
| --- | --- |
| `--papier`, `--carte`, `--surface` | Page, panel and field surfaces |
| `--encre`, `--encre-douce` | Main text and secondary information |
| `--ligne`, `--trait`, `--ombre` | Borders, contrasts and elevation |
| `--foret`, `--foret-fonce`, `--sur-accent`, `--accent-doux` | Primary actions, links and selection |
| `--focus`, `--danger`, `--danger-doux` | Focus outlines, destructive actions and error surfaces |
| `--table-entete`, `--table-alterne`, `--role-*` | Table and badge colors |
| `--duree`, `--courbe` | Shared transition duration and easing |

## Components and states

- `intro-catalogue` groups the page title and contextual actions. `panneau-formulaire` controls padding on shorter forms and error pages.
- `champ` groups controls with labels. Shared rules handle the control border, disabled state, invalid state and visible keyboard focus.
- Simple `select` controls use the themed picker when the browser supports `base-select` and `::picker(select)`. The picker retains the platform control’s keyboard behavior. The chevron flips when opened, a check marks the selection and the focus outline follows the theme. Other browsers use the native menu.
- `bouton`, `bouton-secondaire` and `bouton-danger` indicate primary, secondary and destructive actions.
- `table-scroll` keeps table overflow local and shows focus. `comptes` is the table surface and separator system. `table-gestion` sets the wider minimum and action column only for account management.
- `flux-messages` bounds reading width. `meta-message`, `etat-vide` and pagination maintain consistent states across reports and the inbox.

## Width and layout

- The account form switches to two columns at 40 rem. Long fields and instructions can span the full form.
- At 46 rem and wider, the home and staff catalog retain filters at the side. The wider catalog wrapper can reach 104 rem. The results list places one sheet per row. Each row has a themed course label, grouped metadata and visible actions. The content and action columns wrap independently when space is limited. Below 46 rem the filters sit above the results.
- At 64 rem of width and 48 rem of height, the sidebar can stick while scrolling. The responsive header and panels adapt at narrower widths.
- Menus, buttons and tabs wrap. Large tables scroll independently. The cookie notice leaves room at the bottom of narrow pages. Motion-aware users get reduced transitions.
- [documents.css](../../static/documents.css) styles the native editor and reader with the active theme tokens. Course details are beside the page on wide screens and above it from 58 rem down. Half-width content stacks at 40 rem. Code, tables and zoomed page images scroll inside their own regions. [syntax.css](../../static/syntax.css) supplies light and dark Pygments token palettes.

## Phone layout

Below 46 rem, `mobile.css` changes the following. [mobile.js](../../static/mobile.js) adds the `js-mobile` class that enables the collapsible parts, so the links and filters stay visible without JavaScript.

| Area | Behaviour |
| --- | --- |
| Header | Brand and `bouton-menu` on one sticky row. The open menu lists the navigation and account links and scrolls if needed |
| Filters | `bouton-filtres` folds the course selector and search. They start closed on the home page and open on staff pages |
| Sheets | One full-width card per row, with the read action above star and download and the other actions in two columns |
| Tables | Every `table.comptes` row becomes a card. Column titles come from the `data-label` attribute |
| Controls | Buttons, menu entries and tabs are at least 2.75 rem high. Audit tabs scroll sideways |
| Cookie notice | Smaller text and spacing |

Keep phone rules in `mobile.css`. Check changes at 320, 360 and 390 px wide and at a desktop width.

Verify the default, focused, error and selected states in Paper, Azur and Night. Check the catalog at narrow and wide sizes, and test that account actions remain reachable while the table scrolls. See the [complete token inventory](inventory.md#css-variables).
