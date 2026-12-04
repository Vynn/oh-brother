# Changelog

All notable changes, by version. Versions follow the [roadmap](ROADMAP.md): a minor version per milestone, and until 1.0 patch versions for the builds between them.

## 0.8.0 · unreleased

Oh-Brother builds itself the first time it starts, on every system, Windows included, and keeps everything it writes in its own folder.

### Breaking

- The folder no longer runs straight from a thumbdrive or another drive that won't run programs. Up to 0.7, `run.sh` copied its Python to `~/.cache/oh-brother` on Linux to get round that. Now `run.sh` and `run.bat` say to copy the folder to the computer's disk, so that nothing is written outside it. A thumbdrive can still carry the folder from one computer to another. The copy in `~/.cache/oh-brother` isn't used any more, and can be deleted.

### Added

- `sh run.sh` and `run.bat` build the folder the first time they start. They ask what to build it for, and say how much each choice downloads: the default systems, which Enter chooses; this computer only; or the default systems and extended support. Started without a terminal, `run.sh` says what to run and stops. Tried on Linux x86_64, each choice and with a real download for all five systems; not yet on a Mac or on Windows.
- After an update, they say when this version needs newer packages than the folder has, and offer to get them for each system the folder carries.
- Windows builds for itself: `build.bat` does there what `sh build.sh` does elsewhere, with Windows' own curl and tar. It used to need Linux or macOS. CI builds with it on every change.
- The systems have names. Linux x86_64, macOS Apple Silicon and Windows are the default systems. Linux ARM and macOS Intel have extended support: built and tested on every change, but not tried in real use.
- `sh build.sh --here` builds for this computer only, `--all` for all five systems, and `--os` for the systems named, with commas between. Names given without `--os` work as before.

### Changed

- A plain `sh build.sh` builds the default systems, and this computer too on Linux ARM or an Intel Mac. It used to build for this computer only.
- The build says what it's doing: a numbered line for each step, with what it did and how long it took, and what failed and what to do next. It used to print a line as each part started, then whatever curl or pip said. Steps already up to date are skipped, so a build that stopped finishes where it left off.
- Everything the build writes is inside the folder. Its working files go in `runtime/work`, and are removed when it ends. pip used to keep a copy of everything it downloaded in a cache of its own, in your home folder.
- The build is written in Python (`tools/build.py`) and shared by every system. `build.sh` and `build.bat` only find a Python to run it with. The runtime's version and checksums moved from `build.sh` to `runtime.txt`.
- MarkupSafe is built for each system, so the shared packages come out the same wherever they're built. A build on Windows no longer adds colorama, which the app doesn't use.
- After its first start, the app starts faster: Python keeps the code it compiles in the folder. Measured on Linux, loading its code went from about 0.5 s to about 0.2 s.
- Text in the editor that was too light to read easily is darker. Category counts, row numbers, element kinds, hints, an image's details and the notes in empty lists take the grey that labels use; warnings are a darker amber; "Saved" and "Printer reachable" are in the text colour with a ✓, as the print bar already was; captions on blank elements sit on white, clear of the hatching; and field names in the Data hint are in the text colour. All text now has a contrast of at least 4.5:1 (study: `design/editor-contrast.html`). The editor's colours, text sizes and layout are written down in the development notes.
- Fields, buttons, chips and segmented controls have a darker edge, so a field is easy to find. Copies, in the print bar, was barely visible. The edges were 1.27:1 against the panel and are now 3.41:1, which WCAG asks of a field's edge; buttons take the same edge, so every control looks alike. A field you click into shows the same blue ring as anything reached with the keyboard, where it used to turn its edge blue with a pale glow (study: `design/control-edges.html`).
- The README has "Where to keep it" in place of "Thumbdrives", and a "Building" section. "Updating" also covers copying a new version over the old folder. It also says what the browser keeps after the folder is deleted, and that the app and its build are plain source.
- The licence is stated as GPL-3.0-or-later. The README and the development notes used to say GPL-3.0; the licence text itself is the same.

### Fixed

- An image's web address field looks like the other fields. It was drawn in the browser's own style, square and sunken, and what was typed in it was small and grey.

## 0.7.1 · 2026-12-02

A folder that copies to any thumbdrive, and a build that says when a drive won't do.

### Fixed

- A FAT32 or exFAT thumbdrive built on a Mac didn't start on Linux. Python's files for Linux and macOS hold symbolic links, which those drives can't keep, so macOS writes them in a form of its own, which Linux reads as plain files. The build now removes the links, so the folder holds none and can be copied to any drive. Tried on a FAT drive built on a Mac with Apple Silicon: it ran and printed on the Mac and on Linux.
- Building on a FAT32 or exFAT drive on Linux printed about a thousand errors from tar. It now stops before downloading anything, and says to build on the computer and copy the folder over.
- A build that failed or was stopped with Ctrl+C left a half-made folder behind, such as `runtime/linux-x86_64.new`. It's now removed.

### Changed

- The next `sh build.sh` unpacks Python again for each system it builds, this time without the links.
- The README says where to build for a thumbdrive: on Linux, on the computer; on a Mac, on the drive works too.
- A Mac with Apple Silicon has been used with the printer: built on a FAT thumbdrive, then run, printed from and stopped from it. The README lists it beside Linux.

## 0.7.0 · 2026-11-28

Oh-Brother runs on Windows, and can tell you when a new version is out.

### Added

- Windows 10 and 11 on x86_64, from a thumbdrive or the hard drive. On Linux or macOS, `sh build.sh windows-x86_64` adds Windows' own Python and packages to the folder, so one thumbdrive can carry both; on the PC, double-click `run.bat`. The tests run on Windows on every change, but it hasn't been tried with a printer yet.
- If Windows won't run programs from the thumbdrive, `run.bat` says to copy the folder to the PC. On Linux the app copies its Python elsewhere to get round that; on Windows it's usually a rule set by whoever looks after the PC, so it doesn't.
- The version is shown beside the name, top left; it used to be only in the terminal. Clicking it opens About.
- The app can check GitHub for new versions, once you've said yes: a chip in the top bar asks the first time, and nothing is sent before you answer. It checks when it starts and once a day, and a chip says when a newer version is out, with links to what's new and how to update. *Not now* hides it until the version after; *Check now* checks once, even with checking off. GitHub sees your computer's internet address, and nothing about your templates, data or printer.
- An "Updating" section in the README.

### Changed

- The lines the app prints when it starts, such as "running at …", now appear at once when its output goes to a file or another program. They used to wait until there was more to print.
- The README's screenshots are retaken, with the version beside the name.

## 0.6.0 · 2026-11-12

The printer says what it has loaded, whether it's ready, and how far a print has got.

### Added

- Before printing, the app asks the printer what tape it has and whether anything's wrong. If another tape is loaded, the cover is open or there's no tape, it asks before sending: "The printer has 29 × 90 mm labels loaded; this layout is for 62 mm continuous · black/red. Print anyway?" It used to send the job whatever was loaded, and the printer then stopped with an error. The printer's answer could be wrong, so it only ever asks.
- The printer chip, top right, says what the printer is doing and what tape it has: "Ready · 62 mm black/red", "Printing", or in red "Cover open", "No tape" or "Not answering". It asks the printer every 5 seconds while the editor is in front. It used to show the printer's model and address, which are now in its tooltip, and a dot set only when the app started or the settings were tested.
- When the printer has a tape loaded that the layout isn't for, the print bar says so beside Print, before you press it.
- The print bar follows a print to the end: "Drawing label 120 of 400", "Sending to the printer…", then "Printing 2 of 5" as each label comes out, with a thin line along the bar filling as it goes. It ends with "✓ Printed 5 labels" once the printer has printed them all. It used to stop at "Sent", which meant only that the job had reached the printer. If the printer doesn't show its progress, it still ends with "Sent", and says the printer didn't say when it was done. An error partway, such as the cover opening, shows in the bar, and printing goes on when it's put right.
- While the labels are being drawn, the Print button becomes Cancel. Once they've been sent, the printer has them and they can't be called back, so the button waits.
- *Save PNG*, beside Print, saves the label in the preview as it prints, at 300 dpi with that size stored in the file, so it prints at its real size from another program. It's named after the template and the data row, such as `Bin label, row 3.png`.
- *Test connection* says what the printer reports, such as "Printer reachable · Ready · 62 mm black/red continuous tape" or "Cover open".
- The app asks over SNMP, which Brother's network printers answer from the factory. Read from a QL-820NWB with 62 mm black/red tape, 29 × 90 mm labels, no tape and the cover open; other tapes, errors and printers aren't tested yet. A printer that doesn't answer prints as before.

### Changed

- The README's screenshots are retaken, with the new printer chip and the Save PNG button.

## 0.5.0 · 2026-11-11

The editor from the keyboard, tests for its code, and checked downloads.

### Added

- The editor works from the keyboard. Tab reaches every control, with a blue ring to show where you are. Each element on the label is a stop: Tab to one to select it, and Enter edits its text. The Elements list is one stop: Up and Down move through it, Space selects, Shift with an arrow selects several, Alt with an arrow moves an element forward or backward, and Delete removes it. The data rows are one stop too: Up and Down preview another row and Space ticks it.
- Copy, cut and paste for elements, with Ctrl+C, Ctrl+X and Ctrl+V, and Ctrl+D to duplicate. What's copied pastes into any Oh-Brother window in the same browser, onto any label. On a label smaller than the one it came from, elements are moved onto it and any larger than it are cut down to fit.
- Alt with an arrow key resizes the selected elements, as the arrows alone move them.
- Names for screen readers: buttons that show only a symbol say what they do, each element is named by its kind and text, the buttons that switch between choices say which is on, and warnings are read out as they appear. This hasn't been tried with a screen reader yet.

### Changed

- Everything `build.sh` downloads is checked against a SHA-256 kept in the repository: the Python runtime, every package, and the tool pip uses to build one of them. A download that doesn't match stops the build. Each folder is built beside the one it replaces and swapped in when complete, so a build that fails, or runs with no network, leaves the last working one in place. It used to delete the packages first.
- A data file may hold a million cells, counting every row as wide as the widest. A spreadsheet can name a cell in its last column on every row in a few bytes each: an Excel file under 1 MB took 2.6 GB of memory to read. Such a file is now refused before the memory is used.
- The editor's page says what it may load, in a Content-Security-Policy: its own script and stylesheet and nothing from elsewhere. No other site can show the editor inside its own page, where a click meant for that page could land on Print.
- Requests to the app from a page on another site are refused when the browser says that's where they come from. This adds to the checks already there, and covers the data upload, which they left open. Browsers say so only to this computer's own address, so it does nothing for `--lan`.
- Continuous integration checks the shell scripts with shellcheck, the editor's code with Node and the Python with pyflakes, as well as running the tests.
- The editor's code is split into modules, and the parts that need no page have tests of their own: 81, covering snapping while moving and resizing, every quick layout on every tape, fields and records, undo, image sizes and print counts. They run in a browser, on a page the app serves when started with `--tests`, and under Node in CI. The editor works as before.

### Fixed

- *Cancel* in the printer dialog did nothing while the port held a number out of range. The browser was checking the form before closing it.

## 0.4.2 · 2026-11-10

Large print jobs that stay quick, a question before a big one, and fixes from a review of the code.

### Added

- Printing more than 25 labels asks first. Loading a data file ticks every row, so one click could send the whole file to the printer.
- A print error names the row it happened on, as numbered in the Data table, rather than only "Rendering failed".

### Changed

- Large print jobs are quicker and need far less memory. brother_ql copied the whole job each time it added to it, so each label took longer than the one before, and converting 400 took 9 to 27 s from one run to the next. A label now takes about 9 ms to draw and convert however long the job, so 400 are ready in under 4 s. Labels are also drawn one at a time as the job is built, where all were drawn first: 5,000 labels of 62 × 30 mm needed about 3.7 GB. The jobs are byte for byte the same.
- Column names that repeat in a data file are numbered: a second `name` becomes `name (2)`. Rows are kept by column name, so the second column used to replace the first without a word. Names that differ only in case count as repeats, as field names ignore case.
- Retail barcodes take digits typed in another script, such as full-width １２３ or Arabic-Indic ١٢٣, as the same numbers. They used to be refused with a check digit message that made no sense.
- Printer settings are checked when saved: the port must be a number from 1 to 65535 and the model one of those listed, and the dialog says what's wrong. A settings file that can't be read, or holds a value that can't be used, falls back to the defaults; it could stop the editor from loading.
- Templates and settings are written to a new file, which is then moved into place. A drive that fills up or is pulled out partway through a save leaves the old file whole, where it used to be left cut short.
- Only a template can be saved as one: it needs a layout. A template file that's damaged says so when opened, and one with pieces missing opens with them filled in.
- `{{date}}`, `{{time}}` and `{{datetime}}` are read once for a whole print job, so labels printed as the minute turns all show the same time.
- *Copies* shows the number that will be used, a whole number from 1 to 100. The button used to count labels the app wouldn't print.
- The app holds a continuous label to 5–1000 mm, an element's box to twice the label's size and text to 720 pt, whatever a template asks for. The editor already kept lengths to these; a width of 5000 typed by mistake could ask for gigabytes of memory.

### Fixed

- A QR code with more data than a QR code can hold replaced the whole preview with "Invalid version (was 41, expected 1 to 40)", and stopped a print job. It's now left blank and marked, with a warning, as a barcode with bad data is.
- A character that only looks like a digit, such as ², in a retail barcode stopped the preview with an error.
- The 10-second limit on fetching an image didn't stop a site that sent a byte at a time.
- An image smaller than 128 px on its longer side, such as a 40 px icon, was refused with "doesn't fit in 128 KB even at 128 px". It's now used at its own size.
- An image could land on the wrong element, or be lost with an error, when another element was selected or the image's own was deleted while it was still being read or fetched.
- A width or height cleared or set to 0 left an element that couldn't be picked up on the label. It goes back to the smallest size once typing is done.
- The hint in the Data panel left out `{{datetime}}`.

## 0.4.1 · 2026-11-10

Pillow 13, new screenshots, and a note on red print density.

### Added

- The README says where red's print density is set: on the printer, not in the app, under *Menu* → *Settings* → *Print Density (2 colors)* → *Color 2 (Red)*. Raising it to +2 made red print evenly on the test printer. The printer checklist gains a check for even red.

### Changed

- Pillow is 13.0.0, up from 12.3.0. Labels print exactly as before: every reference image and print job comes out byte for byte the same, on all four platforms.
- The README's screenshots are retaken for 0.4, wider so the data rows are readable, and a third shows the layered shelf tag.

## 0.4.0 · 2026-11-04

Images, a layered shelf tag, and retail barcodes.

### Added

- An image element, for a logo, symbol or picture, printed in black or red. The printer has no grey, so the image becomes dots at print size, and the preview shows exactly which. *Threshold* prints whatever is darker than its slider, which keeps a logo's edges crisp; *Dither* shows shading as a pattern of dots. Transparent parts print nothing, and *Inverted* prints the box and leaves the image's dark parts blank. Images fit their box without stretching, and a small one warns that it may print blocky.
- Images from a file (PNG, JPEG, WebP, GIF or SVG) or a web address, saved with the template. An address is fetched once, by the app rather than the browser, so a template still prints offline. Addresses are checked first, and this computer's own and link-local addresses refused; downloads stop at 10 MB or 10 seconds, and anything that isn't an image is refused. Each image takes up at most 128 KB in a template: the editor shrinks larger ones and shows the size. Images are kept in colour, ready for a two-colour mode later.
- The layered shelf tag, in Retail: a slot for a logo or symbol beside `{{category}}`, the price in an outlined box with an optional `{{note}}` under it, then `{{title}}` and `{{variant}}`. Its thumbnail marks the slot with a star, and the last image chosen fills the slot when switching layouts.
- Barcode types: Code 128 as before, and the retail codes EAN-13 (ISBN-13 and JAN too), EAN-8, UPC-A and ITF-14, with a format hint for each. A retail code needs every digit, check digit included, and ignores spaces and hyphens. A wrong check digit is refused with the right one named; the barcode library would have quietly corrected it into another product's code. A code a digit short suggests a leading zero dropped by a spreadsheet.
- Retail barcodes print in their standard style: digits grouped under each half, the guard bars running down between them, UPC-A's outer digits smaller beside the bars, and bars along the top and bottom of ITF-14. They warn when they're too small for checkout scanners.

### Changed

- Every barcode keeps the blank margins scanners need, its quiet zones, inside its box. Code 128 barcodes used to run to the edges, where text or a box beside one could stop it scanning; they now draw a little narrower.

### Fixed

- Quick-layout thumbnails drew outline-only boxes as solid blocks.
- A barcode warning appeared once for every barcode it applied to.

## 0.3.5 · 2026-11-01

Exact package versions, tests on four platforms, and labels laid out the same on every computer.

### Added

- Continuous integration on GitHub Actions. Every push to `main`, version tag and pull request builds the app from scratch and runs the tests on Linux x86_64, Linux ARM, macOS on Apple Silicon and macOS on Intel. When output differs from a reference, the differing images or print jobs are attached to the run.
- A monthly run with the newest version of every package, so an upstream release that would break the app shows up before the versions are raised.
- A [printer checklist](docs/printer-checklist.md) for what only a real printer can show, to go through before a release that changes printing.

### Fixed

- Text came out slightly differently on different computers. Pillow lays text out with Raqm when the computer has the FriBiDi library, and otherwise with its basic layout, which moved some glyphs by a dot. Text now always uses the basic layout, so a template prints the same everywhere. The first macOS test run found this.
- On macOS, the port check could let the app share a port another program was listening on, so with `--lan` the app's own window could open the other program. This came in with 0.3.2, and the first macOS test run found it.

### Changed

- Every package is pinned to an exact version, dependencies included, so every build of a version gets the same app.
- Right-to-left text, and scripts whose letters change shape or join, such as Arabic, Hebrew or Devanagari, aren't laid out correctly. Before, Pillow could shape them on computers that had FriBiDi.

## 0.3.4 · 2026-10-31

Faster printing on two-colour tape, and a fuller test suite.

### Added

- Tests for drawing and printing. Ten layouts are compared pixel for pixel with reference images, and four print jobs byte for byte with reference jobs, so a change to what's drawn or sent shows up at once. A fake printer on this machine receives real print jobs and answers the printer test. Another test starts `run.sh`, asks it for a page, and stops it with Ctrl+C. After an intended change, `UPDATE_REFERENCES=1 sh test.sh` rewrites the reference files.

### Changed

- Printing on two-colour tape is about two and a half times as fast: 100 labels take about 2 s rather than 5.5 s. brother_ql separated red from black one pixel at a time; the app now does it with Pillow, and the print jobs are byte for byte the same. This also stops using `Image.getdata`, which Pillow 14 removes.
- `render.py` is split: tape sizes are in `tapes.py` and field filling in `fields.py`.
- The data endpoint is `POST /api/data`, not `/api/csv`, since it reads any data file.
- The editor finds fields with the server's own tag pattern and built-in field names, sent in `/api/meta`, rather than a copy of them. Panels are redrawn by one function, and text defaults are defined once.

## 0.3.3 · 2026-10-31

Quicker large data files, more text options, and comments brought up to date.

### Added

- Text has *Max size* and *Line spacing*. Max size limits how large shrink-to-fit text grows, and is off while a size is set. Line spacing sets the gap between lines: 1 is normal. Both could already be set in a template file, but not in the editor.

### Fixed

- With large data files, every click on a row or tick of its box rebuilt the whole rows table: about 0.7 s per click at 5,000 rows. The table is now built once, when the data loads, and clicks and ticks update it in place.
- A data file that couldn't be loaded reported in the print bar. The message now shows beside *Load data…*.
- Changing the label's size or direction rounded element positions to 0.1 mm, which could move a snapped centre off by up to 0.05 mm. Positions now keep 0.01 mm, as everywhere else.

### Changed

- Barcodes are listed as *Barcode* in the elements list, as on the add button and in the properties panel. They were listed as *Code*.
- The `hidden` element option is gone. Nothing in the editor set it.
- Code comments are checked against the code and brought up to date, and the developer notes now cover the inch grid and every header the preview sends.

## 0.3.2 · 2026-10-31

Safer template saving, tidier separators, UTF-16 data, and launcher fixes.

### Fixed

- Saving a template replaced one of the same name without asking. Since 0.3.1 your templates aren't in the repository, so the old one was gone for good. Saving now asks first.
- Template names were changed without telling you. Anything but letters, digits, spaces, `-` and `_` was dropped, so saving as "Bin label!" replaced "Bin label". Names are now kept as typed. A name that can't be a file name on Windows, macOS or Linux is refused, with the reason.
- A save request the app refused, because its content wasn't a template, emptied the template it named.
- A failed save showed no message. Saving, opening and deleting templates now report on a line under the name box.
- Data saved by Excel as *Unicode Text* (UTF-16) was refused as not text.
- If the default browser's `.desktop` file couldn't be parsed, no window opened, and the app kept running, since no window ever connected. It now falls back to `xdg-open`.
- Restarting the app within about a minute moved it to the next port, because the last run's connections were still closing. On the new port the editor's saved layout, units and open categories weren't found, since the browser keeps them per address.
- With `--lan`, the free-port check tested only `127.0.0.1`. A port in use on another network address stopped startup with an error.

### Changed

- A separator between fields (`·` `,` `;` `/` `|` or a dash) goes with an empty field beside it. `Ada · · Paris` now prints `Ada · Paris`, and `{{city}}, {{postcode}}` with no postcode prints `Paris` rather than `Paris,`. A dash starting a line stays, and so do brackets and colons.
- With `--lan`, the app also prints the address other devices use.

## 0.3.1 · 2026-10-30

Fixes, requests from other sites refused, and samples kept apart from your templates.

### Added

- Tests for the server side, using Python's built-in `unittest`, so nothing more is installed. Run them with `sh test.sh`.

### Fixed

- *Cut each label* was ignored, and every label was cut, whenever a label had hidden text or a blank QR code or barcode. This came in with 0.2.2.
- The print warning for blank QR codes and barcodes counted codes instead of labels, so two empty codes on one label read "on 2 labels".
- Some errors while printing or loading data showed only "500 Internal Server Error": a copies value that isn't a number, an unknown tape, or a damaged spreadsheet. Every error from the app now comes back as a message the editor shows, and a damaged spreadsheet is reported as damaged.

### Changed

- Requests from other sites are refused. A web page open in the same browser could send a print job or change the printer address. The app now accepts changes only as JSON, which other sites can't send without the app's permission, and answers only to its own names, `127.0.0.1` and `localhost`, unless started with `--lan`.
- Sample templates and data are in a new `samples/` folder, listed after your own templates as *Sample: Bin label*. They open like any template but can't be saved over or deleted. Opening one leaves the name box empty, so saving makes a copy under a name of your own. `data/` now holds only your templates and settings, and is no longer part of the repository. An existing `data/templates/Bin label.json` stays, as a template of your own.
- The sample template and sample data use lowercase fields: `{{item}}`, `{{location}}` and `{{code}}`.

## 0.3.0 · 2026-10-30

Data from spreadsheets, and fields that tidy up after themselves.

### Added

- Data can be loaded from OpenDocument spreadsheets (`.ods`, `.fods`), Excel workbooks (`.xlsx`) and JSON as well as CSV and TSV, with no extra packages. Spreadsheets give their first sheet. The button is now *Load data…*.
- Empty fields are hidden. They print as nothing and now show as nothing in the preview too, instead of their `{{tag}}`. In text, spaces beside an empty field go with it, a line left blank by empty fields is removed, and an element whose fields are all empty isn't drawn at all, fixed text and inverted bars included. The editor marks such text with a hatched placeholder.

### Fixed

- When a layout change brought in new fields, the first preview was drawn without their values. It now redraws once the fields are known.
- Spreadsheets and other binary files picked as data were read as rows of garbage. They're now read properly if supported, or refused with a message naming the formats that work.

### Changed

- Field names ignore case: `{{Code}}`, `{{code}}` and `{{CODE}}` are the same field, and so are built-ins such as `{{Date}}` and CSV columns named in fixed text. The Data table lists each field once, as first spelled. Templates and saved work from earlier versions are converted when loaded.
- Quick layouts and the hints use lowercase field names (`{{title}}`, `{{body}}`, `{{code}}`, `{{price}}`), matching the built-ins.

## 0.2.2 · 2026-10-30

Code placeholders, and the app closes with its window.

### Added

- Empty QR codes and barcodes show a placeholder in the editor: blue hatching with a caption such as "QR · no data", or "Barcode · invalid data" when a barcode can't encode its data. It is drawn only in the editor, never into the label, so it can't print or be mistaken for a code.
- Printing warns when a QR code or barcode was blank on any label, with the number of labels affected.
- The app stops by itself about 10 seconds after its last window or tab closes, so a reload doesn't stop it. This applies when `run.sh` opened the browser; with `--no-browser` or `--lan` it runs until Ctrl+C.

### Changed

- On Linux, the app opens in a new window of the default browser instead of a tab, for Firefox, Chrome, Chromium, Brave, Edge, Vivaldi and similar browsers.

## 0.2.1 · 2026-10-29

Metric or imperial units.

### Added

- A Units switch in the Label section: millimetres (the default) or inches. Lengths, positions, sizes and readouts are shown and typed in the chosen unit, and tape names gain their width in inches. Templates and layouts are still stored in millimetres, so they work in either unit. Each browser remembers its choice.
- In inches, the snap grid and arrow-key nudge are 0.02 in, or 0.1 in with Shift.

## 0.2.0 · 2026-10-29

Undo, and more quick layouts that adapt to the label.

### Added

- Undo and redo for every change to the label: Ctrl+Z, and Ctrl+Shift+Z or Ctrl+Y, plus buttons in the top bar. The last 100 steps are kept. A drag or a burst of typing counts as one step.
- Eleven quick layouts: Two columns, QR only, Bin label, Date stamp, Filament spool, Cable flag, Return address, and price and sale tags with a barcode or QR code.
- Quick layouts are grouped into collapsible categories, each showing how many of its layouts fit the current label. Open categories are remembered.

### Changed

- Quick layouts adapt to the label's shape. On long, narrow labels, parts sit side by side, and the red header becomes a red block at the start.
- Quick-layout margins scale with the label, from 2 mm on 62 mm tape down to 0.5 mm on 12 mm tape.
- Quick-layout thumbnails are drawn at the current label's shape. Layouts that can't fit are greyed out, with the reason in a tooltip.
- Quick layouts share field names: `{{Title}}`, `{{Body}}` and `{{Code}}`. Switching layouts keeps typed values.
- Applying a quick layout no longer asks for confirmation; undo restores the previous layout.
- The sample CSV and the *Bin label* template use a `Code` column instead of `SKU`, matching the quick layouts.

## 0.1.2 · 2026-10-29

Multiple selection and chained fields.

### Added

- Multiple selection: Shift- or Ctrl-click, drag across empty space, or Ctrl+A. The elements list follows the same clicks.
- Moving, nudging, duplicating and deleting the whole selection. The selection's bounding box snaps like a single element.
- Align several elements to each other or to the printable area, and distribute three or more with equal gaps.
- Colour for every selected element at once.
- The element whose text is being typed is outlined on the label and tagged *Editing*. Double-click an element on the label to jump to its text field.
- Chained fields: a field's fixed text can include other fields (`{{SKU}}` = `P-{{Item}}`) and any CSV column. Loops are caught and reported. CSV cells are never expanded.

### Changed

- Deleting an element clears the selection instead of selecting the next one.

## 0.1.1 · 2026-10-29

A smoother editor.

### Added

- Snapping: element edges and centres snap to the printable area's edges and centre and to other elements, with guide lines. Alt turns it off.
- Resize handles on every corner and edge (corners only for QR codes and small elements).
- Align buttons for the selected element: left, centre, right, top, middle, bottom.
- The label is drawn at its cut size, with a dashed line around the printable area. The readout shows both sizes.

### Changed

- The preview updates live while dragging, instead of after the pointer stops.
- Dragging no longer stalls when a preview arrives mid-drag.
- Previews are sent as plain PNG images rather than base64 JSON.

## 0.1.0 · 2026-10-29

The first build. A pre-release.

### Added

- Label printing to a network Brother QL-820NWB over TCP port 9100, in black, or black and red on DK-2251 tape.
- A preview that is the exact 300 dpi, 1-bit bitmap sent to the printer.
- Elements: text (shrink-to-fit, wrapping, inverted), QR codes, Code 128 barcodes, and boxes and lines, each in black or red.
- An editor with drag-to-move, drag-to-resize, and arrow-key nudging.
- Six quick layouts, and templates saved in `data/templates/`.
- Fields: `{{Name}}` in any text, QR code or barcode, filled from fixed values or from a CSV column. Built-in fields: `{{date}}`, `{{time}}` and `{{datetime}}`.
- CSV import with automatic delimiter and encoding detection, row selection, and per-row preview.
- Every continuous and die-cut QL tape, with layouts scaling to fit when the tape, length or text direction changes.
- A portable folder: a bundled Python runtime and packages, with nothing installed on the host. On drives that don't allow running programs, the runtime is copied once to `~/.cache/oh-brother/`.
