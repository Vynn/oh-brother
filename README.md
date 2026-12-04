# Oh-Brother

Label printing for a network Brother QL-820NWB, in black or in black and red. It's a local web app that runs from its own folder. Nothing is installed anywhere else: copy the folder where you want it, and delete the folder to remove it.

> **Status: pre-release.** Version 0.7.1 is the current build. Anything may change. See the [roadmap](ROADMAP.md) and [changelog](CHANGELOG.md).

![The Oh-Brother editor: a red and black bin label previewed from row 3 of a parts CSV, with the field mapping and rows below it and the selected element's properties on the right](docs/images/editor-csv.png)

## Requirements

- A Brother QL-820NWB on the network. Other two-colour QL models (QL-800, QL-810W) are selectable but untested.
- For red: DK-2251 tape (62 mm, black and red), also sold as the DK-22513 3-pack.
- One of the **default systems**: Linux on x86_64, a Mac with Apple Silicon, or Windows 10 or 11 on x86_64. Windows is new in 0.7 and hasn't been tried with a printer yet: see [Windows](#windows).
- Or one with **extended support**: Linux on ARM, or a Mac with an Intel processor. These are built and pass the tests on every change, but haven't been tried in real use: see the [roadmap](ROADMAP.md).
- Internet the first time, to download Python and the packages the app uses.

## Run

Put the folder where you want to keep it, on the computer's own disk (see [where to keep it](#where-to-keep-it)). Then, in a terminal in the folder:

```sh
sh run.sh
```

On Windows, double-click `run.bat` instead: see [Windows](#windows).

The first time, it asks what to build the folder for, and says how much each choice downloads:

1. **The default systems**, so the folder runs on Linux x86_64, macOS Apple Silicon and Windows. This is what Enter chooses. On Linux ARM or an Intel Mac, this computer is added.
2. **This computer only**, the smallest download.
3. **The default systems and extended support**: Linux ARM and macOS Intel too.

It downloads Python and the packages, checks each download against a checksum kept in the repository, and starts the app, in a minute or so. After an update, it says when the folder needs newer packages and offers to get them. To build it yourself, see [Building](#building).

The app opens in a new window of your default browser (on macOS it may be a tab). Click the printer chip (top right) and enter the printer's IP address. The printer's port is 9100, which is already filled in. From then on the chip says what the printer is doing and what tape it has, such as "Ready · 62 mm black/red" or, in red, "Cover open".

The app stops by itself about 10 seconds after you close its last window or tab, so a reload won't stop it. Ctrl+C in the terminal also stops it.

The version is beside the name, top left. The first time, a chip beside it asks whether the app may check GitHub for new versions. Until you say yes, it never does. With checking on, it asks GitHub when it starts and once a day, and when a newer version is out, a chip says so, such as "0.7.1 is out". Click the chip or the name for what's new, how to update, *Not now* (which hides the chip until the version after), and the setting. *Check now* checks once, even with checking off. GitHub sees your computer's internet address and that something asked for Oh-Brother's releases. Nothing about your templates, data or printer is sent.

| Option | Effect |
|---|---|
| `--no-browser` | Don't open a browser; keep running until Ctrl+C |
| `--port N` | Port for the app in your browser (default 8620; the next free one is used if it's taken) |
| `--data DIR` | Use another data folder for templates and the printer address (default `data` next to `run.sh`) |
| `--lan` | Allow other devices on the network to use the app, and print the address they use. It keeps running until Ctrl+C. There's no login, so only use this on a trusted network. |

## Use

- **Label:** tape, length (continuous tape), and text direction (across or along the tape). The layout scales when these change.
- **Units:** millimetres or inches, for every length you see or type. Templates work in either. The app remembers your choice.
- **Quick layouts** replace the current elements with a starting layout, arranged for the label's shape: on long, narrow labels, parts sit side by side. The thumbnails show each layout as it would come out on the current label, and layouts that can't fit are greyed out. Values you've typed carry over, since the layouts share field names (`{{title}}`, `{{body}}`, `{{code}}`, `{{price}}`), and so does an image you've chosen.
  - **Basic:** single line, title and body, red header, two columns.
  - **Storage and inventory:** text and QR code, barcode, QR only, bin label.
  - **Dates and tracking:** date stamp ("Opened" and today's date), filament spool ("Dried" and today's date).
  - **Cables and mailing:** cable flag, address, return address. The cable flag prints the text twice with 15 mm of blank tape between, which wraps around a cable up to about 4.5 mm thick; the two ends stick together back to back.
  - **Retail:** price tags in black, and sale tags with a red banner and price, each with a barcode or QR code of the SKU (`{{code}}`). Sale tags need red tape. The layered shelf tag has an image slot for a logo or symbol beside `{{category}}`, the price in an outlined box with an optional `{{note}}` under it, then `{{title}}` and `{{variant}}`.
- **Undo:** Ctrl+Z, or the arrows in the top bar, undoes the last 100 changes. Redo with Ctrl+Shift+Z or Ctrl+Y. Inside a text box, these keys undo typing in that box.
- **Editor:** the label is shown at its cut size. The dashed line is the printable area.
- **Elements:** text, QR code, barcode, image, and box or line, each in black or red.
  - Drag to move. Drag a corner or edge handle to resize.
  - Edges and centres snap to the printable area's edges and centre, and to other elements, with a guide line. Otherwise they snap to a 0.5 mm grid (0.02 in when using inches). Hold Alt to place freely.
  - The align buttons place the selected element at the left, centre or right, and top, middle or bottom of the printable area.
  - Arrow keys nudge the selection (Shift for bigger steps), and with Alt they resize it. Delete removes it.
  - Text size 0 shrinks the text to fit its box, up to *Max size* if one is set. *Line spacing* sets the gap between lines: 1 is normal, 1.5 is half as much again.
  - Text is laid out the same on every computer. Right-to-left text, and scripts whose letters change shape or join, such as Arabic, Hebrew or Devanagari, aren't laid out correctly.
  - Barcodes: Code 128 for any text, or the retail codes EAN-13 (ISBN-13 and JAN too), EAN-8, UPC-A and ITF-14 (outer cartons). A retail code needs every digit, check digit included, and spaces and hyphens are ignored. Digits typed in another script, such as full-width １２３, count as the same numbers. A wrong check digit is refused, with the right one named, rather than quietly corrected into another product's code. Retail codes print in their standard style: the digits grouped under the bars, the guard bars running down between them, and bars along the top and bottom of ITF-14. Every barcode keeps the blank margins scanners need inside its box, and warns when it's too small to scan reliably.
  - While you type in a text field, its element is outlined on the label and tagged *Editing*. Double-click an element on the label to jump to its text, or to choose an image.
  - Images: PNG, JPEG, WebP, GIF or SVG, chosen from a file or fetched from a web address, and saved in the template. An address is fetched once, when you enter it, so a template still prints offline. Addresses on this computer can't be used. The printer has no grey, so an image prints as dots in one colour, and the preview shows exactly which. *Threshold* prints whatever is darker than the slider's level, which keeps a logo's edges crisp; *Dither* shows shading as a pattern of dots, for photos. Transparent parts print nothing. *Inverted* prints the box and leaves the image's dark parts blank. Images fit their box without stretching. A small image warns that it may print blocky. Each image takes up at most 128 KB in a template: the editor shrinks larger ones to fit, and the properties panel shows the size.
- **Several elements:** Shift- or Ctrl-click to add or remove one, drag across empty space to select every element the rectangle touches, or press Ctrl+A. Drag any of them to move them together.
  - Align them to each other (Selection) or to the printable area (Label).
  - Distribute three or more with equal gaps. The outermost two stay put.
  - Colour, Duplicate and Delete apply to all of them.
- **Copy and paste:** Ctrl+C, Ctrl+X and Ctrl+V copy, cut and paste the selected elements, and Ctrl+D duplicates them. What's copied stays inside the app: it pastes into any Oh-Brother window in the same browser, onto any label, but not into other programs. Pasted onto a smaller label, elements are moved onto it, and any larger than it are cut down to fit.
- **Keyboard:** Tab reaches every control, and a blue ring shows where you are. On a Mac, use Cmd where this page says Ctrl.
  - Each element on the label is a stop. Tab to one to select it, then use the arrow keys as above, or Enter to edit its text.
  - The Elements list is one stop. Up and Down move through it, Space selects an element, and Shift with an arrow selects several. Alt with an arrow moves an element forward or backward, and Delete removes it.
  - The data rows are one stop. Up and Down preview another row, as do Page Up, Page Down, Home and End, and Space ticks or unticks it.
- **Fields:** `{{name}}` in any text, QR code or barcode becomes a field. Names ignore case, so `{{Code}}` and `{{code}}` are the same field. Fill it with fixed text or a column from a data file. Built-in fields: `{{date}}`, `{{time}}` and `{{datetime}}`.
  - Fixed text can include other fields: set `{{code}}` to `{{item}}` or `P-{{item}}-{{date}}`. It can also name any data column, even one the label doesn't use. A field named only here gets its own row.
  - Values from data cells are printed exactly as written, `{{…}}` included.
  - Empty fields print as nothing, in the preview too. In text, the spaces beside an empty field go with it, and a line left blank by empty fields is removed, so the lines below move up. If every field in a text element is empty, the whole element is hidden, fixed text included: `SKU {{code}}` with no code prints nothing. The editor marks it with a hatched placeholder. A separator between fields (`·` `,` `;` `/` `|` or a dash) goes with an empty field beside it, so none is left doubled or dangling: `{{city}}, {{postcode}}` with no postcode prints `Paris`, and `{{name}} · {{street}} · {{city}}` with no street prints `Ada · Paris`. A dash starting a line stays, and so does other punctuation, such as brackets and colons.
  - Fields that refer to each other in a loop are left blank on the label, and a warning names them.
- **Data:** load a file, map fields to columns, click a row to preview it, and tick the rows to print. The first row holds the column names. A name that repeats an earlier one is numbered, so a second `name` column becomes `name (2)`.
  - **CSV and TSV**, with commas, semicolons, tabs or pipes, including Excel's *Unicode Text*.
  - **OpenDocument spreadsheets** (`.ods`, `.fods`) and **Excel workbooks** (`.xlsx`): the first sheet is read. `.ods` cells come through as they're displayed. `.xlsx` dates appear as `YYYY-MM-DD`, but other number formats such as currency and percentages aren't applied, so format those cells as text if the exact look matters. Old `.xls` files aren't supported.
  - **JSON**: a list of objects (keys become columns) or a list of lists.
- **Save PNG** saves the label in the preview as it prints, at 300 dpi, so it prints at its real size from another program. It's named after the template and the data row, such as `Bin label, row 3.png`.
- **Print:** one label for each ticked row, or a single label without data, times *Copies* (up to 100). *Cut each label* cuts after every label; without it they come out as one strip. Printing more than 25 labels asks first, since loading a data file ticks every row. If a label can't be drawn, the message names its row and nothing is printed. The print bar follows the print, "Drawing label 120 of 400", then "Printing 2 of 5" as each label comes out, and ends with "✓ Printed". While labels are still being drawn, the Print button cancels; once they're sent, the printer has them.
- **Templates** save the layout, fixed values and column mapping, in `data/templates/`. Samples from the `samples/` folder are listed after your own, as *Sample: Bin label* and so on. They open like any template but can't be changed, so save one under a name of your own to keep your edits. `samples/parts.csv` is sample data for *Sample: Bin label*.
  - Saving under a name already in your list asks before replacing that template.
  - Names are used as file names, so they can't contain `/ \ : * ? " < > |`, start or end with a dot, or be longer than 60 characters.

![Two elements dragged together, with a snap guide across the label, the align and distribute panel on the right, and a chained field, INS-{{size}}-5, printing as INS-M3-5](docs/images/multi-select.png)

![The Layered shelf tag quick layout: a star image beside the category, the price in an outlined box with a note under it, then the product name and variant, with the Retail quick layouts on the left and the image's properties on the right](docs/images/layered-shelf-tag.png)

The preview is exactly what prints. If the printer has a tape loaded that the layout isn't for, the print bar says so. Before printing, the app asks the printer what tape it has and whether it's ready. If another tape is loaded, the cover is open or there's no tape, it asks before sending, since the printer's answer could be wrong. *Test connection* says what the printer reports, such as "Ready · 62 mm black/red continuous tape". The printer is asked over SNMP, which Brother's network printers have switched on from the factory. A printer that doesn't answer prints as before, and "Sent" then means the job reached it.

**Red too light or uneven?** How dark red prints is a setting on the printer, not in the app. On the QL-820NWB it's under *Menu* → *Settings* → *Print Density (2 colors)* → *Color 2 (Red)*; Brother's Printer Setting Tool has it as *Print Density (Red)*. Raising it to +2 made red print evenly on the printer the app is tested with. Lines across solid red areas are a different problem, which [Brother's FAQ](https://support.brother.com/g/b/faqend.aspx?c=us&lang=en&prod=lpql820nwbeus&ftype3=100182&faqid=faqp00100315_000) fixes by turning or cleaning the roller.

## Where to keep it

The folder is the whole app, and everything it writes stays inside it: your templates and settings in `data`, and Python and the packages in `runtime` and `vendor`. Nothing is installed anywhere else, so deleting the folder removes it all, but for one thing: your browser keeps the label you were editing, your units, which categories are open and any copied elements, for the app's address (`http://127.0.0.1:8620` unless you chose another port). Clearing that site's data in the browser removes them.

- Keep it on the computer's own disk, in your home folder or Documents, for example. Not in a folder only an administrator can write to, such as Program Files on Windows: the app saves your templates and settings in its own folder.
- It runs where it is, not from a thumbdrive or another drive that won't run programs; `run.sh` and `run.bat` say so if Python doesn't start. A thumbdrive is fine for carrying it: copy the folder onto the drive, then onto the other computer.
- One folder can carry several systems, and then runs on each without building again. The first and third choices on the first run do that. On a computer the folder doesn't carry, `sh run.sh` offers to build it there.
- `sh run.sh` works even when the folder has lost its executable flags, as copies through a thumbdrive or a zip may.
- Up to 0.7, `run.sh` copied its Python to `~/.cache/oh-brother` when the drive wouldn't run programs. That copy isn't used any more, and can be deleted.

## Building

`sh run.sh` builds the folder on its first run. To build it yourself, or for other systems, run `sh build.sh` (`build.bat` on Windows) in the folder:

| Command | Builds the folder for |
|---|---|
| `sh build.sh` | The default systems: Linux x86_64, macOS Apple Silicon and Windows, and this computer if it's another |
| `sh build.sh --here` | This computer only |
| `sh build.sh --all` | The default systems and extended support: Linux ARM and macOS Intel too |
| `sh build.sh --os NAME,NAME` | The systems named: `linux-x86_64`, `linux-aarch64`, `macos-arm64`, `macos-x86_64`, `windows-x86_64` |

- What's already up to date is skipped, so a build that stopped finishes where it left off, and one that failed leaves the last working build in place.
- Every download is checked against a checksum kept in the repository, and one that doesn't match stops the build.
- The build needs internet. To prepare a folder for a computer without it, build it with `--os` naming that computer's system, then copy it over.
- It writes only inside the folder: its working files go in `runtime/work`, and are removed when it ends.

The app and its build are plain source, Python, HTML, CSS and JavaScript, which you can read and change: nothing in the folder is compiled from it. The only compiled parts are Python itself and two packages, Pillow and MarkupSafe, downloaded from their publishers and checked against the checksums in `runtime.txt` and the requirements files.

## Windows

Windows 10 or 11 on x86_64. Windows 11 on ARM should run it through its x64 emulation, untested. The tests and the build run on Windows on every change, but it hasn't been tried with a printer yet, and neither has the first run.

1. Put the folder on the PC, for example in Documents. Not in Program Files: the app keeps your templates and settings in its own `data` folder, and only an administrator can write there.
2. Double-click `run.bat`. The first time, it asks what to build the folder for, as on Linux and macOS, and builds it with Windows' own curl and tar, which come with Windows 10 from version 1803 on.
3. A Command Prompt window stays open while the app runs, and the editor opens in your default browser.

- The app stops by itself about 10 seconds after you close its browser window, and the Command Prompt window closes with it. Ctrl+C in that window stops it too; Windows may then ask "Terminate batch job (Y/N)?", and either answer closes it.
- Options go after the name, in a Command Prompt: `run.bat --lan`. With `--lan`, Windows Firewall may ask whether Python may accept connections: allow it on private networks only.
- If Windows doesn't start the app's Python, `run.bat` says so. Windows, or antivirus software, can be set not to run programs from some places, such as a thumbdrive or a network drive: copy the folder to the PC and start it there.
- Not tried yet: Windows marks files downloaded with a browser, and may ask before running `run.bat` from a folder unzipped from such a download.

## Updating

Your templates and settings are in the `data` folder. Everything else is the app, which an update replaces without touching `data`. Stop the app first, then:

- **A folder you got with git:** run `git pull`, then `sh run.sh`. It offers to get the newer packages the new version needs, for each system the folder carries.
- **A folder you downloaded:** download the new version's source code from its page on GitHub and unpack it. Move your `data` folder into it, then start it with `sh run.sh` (or `run.bat`), which builds it as on a first run. Keep the old folder until the new one works, then delete it.
- **Or copy the new version over the old folder.** `data` isn't in the download, so it stays as it is, and so do `runtime` and `vendor`, which `sh run.sh` then updates. Files the new version no longer has stay behind; they do no harm.
  - On Windows, copying the new folder onto the old one merges the two, and asks before replacing files.
  - On a Mac, don't drag the new folder onto the old one in Finder: its default, *Replace*, deletes the old folder, `data` included. Open the new folder, select everything in it, and drag that into the old folder, choosing *Replace*. That replaces the app's own files and folders, and leaves `data`, `runtime` and `vendor` alone.

See the [changelog](CHANGELOG.md) for what changed.

## Development

See [development](docs/development.md) for the folder layout, how printing works, tests and CI, and third-party code. Before a release, go through the [printer checklist](docs/printer-checklist.md): each of its sections says which changes it's for.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE). Bundled fonts keep their own licences, listed in [development](docs/development.md#third-party-code).
