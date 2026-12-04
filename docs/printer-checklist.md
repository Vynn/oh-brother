# Printer checklist

The tests compare every label image and print job byte for byte, but they can't show what the printer does with them, or what a real computer does with the folder. Before a release that changes printing (`render.py`, `printer.py`, `tapes.py`, `barcodes.py`, or the Pillow, brother_ql or python-barcode versions), go through the printing sections on a real QL-820NWB. It takes about ten minutes and a metre or so of tape. The sections from "Windows" on say for themselves which changes they're for.

Start the app with a separate data folder, so your own templates and settings stay out of it:

```sh
sh run.sh --data /tmp/oh-brother-check
```

Note anything that fails, with a photo of the label, before releasing.

## Connection

- [ ] Enter the printer's address with the printer chip, top right. *Test connection* says "Printer reachable".

## Two-colour tape (DK-2251)

- [ ] Open *Sample: Bin label*, load `samples/parts.csv`, tick three rows, and print. Three labels come out, each with its own item, location and code.
- [ ] The location prints red and the item and QR code black. Red and black line up, with no red specks in black areas or the other way round.
- [ ] Red is even and as dark from one label to the next. If it's light or uneven, raise *Print Density (Red)* on the printer (*Menu* → *Settings* → *Print Density (2 colors)* → *Color 2 (Red)*); +2 fixed it on the test printer. Note the setting used with the results.
- [ ] The QR code scans with a phone and gives the row's code, such as `BLT-M3-10`.
- [ ] With *Cut each label* on, each label is cut off. With it off, nothing is cut, and the labels come out as one strip.
- [ ] Two copies of one row give two identical labels.

## Size and direction

- [ ] A continuous label set to 50 mm measures the *Cut* size shown under the preview, give or take 0.5 mm.
- [ ] With *Along tape*, the text runs along the tape and reads the right way round, as in the preview.
- [ ] A barcode, from the *Barcode* quick layout, scans with a phone.

## Images and barcodes

- [ ] An image element with a logo, on *Threshold*, prints with crisp edges, dot for dot as in the preview. In red, on two-colour tape, it prints red.
- [ ] The same image on *Dither* shows its shading as a fine pattern of dots.
- [ ] Barcodes of each retail type scan with a phone or a checkout scanner and give their digits: EAN-13 `4006381333931`, EAN-8 `96385074`, UPC-A `036000291452`, and ITF-14 `15400141288763`, which prints with bars along its top and bottom.
- [ ] A Code 128 barcode with text or a box right beside it still scans: the quiet zones keep it clear.

## Other tapes, if you have them

- [ ] On black-only tape, a red element prints black, and the editor warned about it before printing.
- [ ] On die-cut labels, the print sits inside the label, as in the preview.
- [ ] On 12 mm or 29 mm continuous tape, the *Single line* quick layout prints in full, with nothing cut off at the edges.

## Printer status

- [ ] With DK-2251 loaded, *Test connection* says "Printer reachable · Ready · 62 mm black/red continuous tape", and the printer chip says "Ready · 62 mm black/red".
- [ ] Open the cover: within about 5 seconds the chip turns red and says "Cover open". Close it, and it's back to "Ready".
- [ ] With 29 × 90 mm labels loaded and a 62 mm layout open, the print bar says "29 × 90 mm labels loaded · this layout is for 62 mm continuous · black/red". Switching the layout to 29 × 90 mm makes it go.
- [ ] With the cover open, *Test connection* says "Cover open", and *Print* asks "Cover open. Print anyway?". Cancel sends nothing.
- [ ] With 29 × 90 mm labels loaded and a 62 mm layout, *Print* asks, naming both tapes. *OK* prints anyway.
- [ ] With no roll in, *Print* asks "No tape. Print anyway?".
- [ ] With black-only 62 mm tape, *Test connection* says "62 mm continuous tape", without "black/red". Not yet checked: this is the guess about byte 25 in the developer notes.

## Print progress

- [ ] Print 3 labels with *Cut each label* on. The print bar shows "Printing 1 of 3", "2 of 3", "3 of 3", the line along its top fills, and it ends with "✓ Printed 3 labels" a few seconds after the last one is cut.
- [ ] Print 3 labels with *Cut each label* off. They come out as one strip, the bar counts 1, 2 and 3 of 3 all the same, and ends "✓ Printed 3 labels".
- [ ] Open the cover partway through a job. The bar says "Cover open · … printed; it goes on once that's put right" in red. Close it: the job goes on and ends "Printed".
- [ ] Start a long job, 100 copies, and press Cancel while it says "Drawing label …". It says "Cancelled · nothing was sent", and nothing prints.
- [ ] *Save PNG*, then print the PNG from another program at 100 %: it comes out the size of the label.

## Windows

Before a release that changes `run.bat`, `build.bat` or the Windows build, on a Windows PC, with a fresh copy of the folder in Documents. To keep your own templates out of it, start it from a Command Prompt with `run.bat --data %TEMP%\oh-brother-check`.

- [ ] Double-click `run.bat`. It asks what to build the folder for. Enter builds the default systems, with a numbered line for each step, then the editor opens in the default browser, and the printer chip says what the printer has loaded.
- [ ] Print a black and red label. It matches the same label printed from Linux.
- [ ] *Save PNG* saves the file through the browser.
- [ ] Close the browser window. The app stops within about 10 seconds, and the Command Prompt window closes.
- [ ] Start it again: it goes straight to the editor. Press Ctrl+C in the Command Prompt window. It stops.
- [ ] On a second fresh copy, answer 2: it builds Windows only, and the editor opens.
- [ ] `run.bat --lan` in a Command Prompt. Another device on the network opens the address it prints, once Windows Firewall has allowed it.

## First run and the folder

Before a release that changes `build.sh`, `run.sh` or `tools/build.py`, on Linux and on a Mac, with a fresh copy of the folder on the computer's disk.

- [ ] `sh run.sh` asks what to build the folder for. Enter builds the default systems, then the editor opens and prints.
- [ ] On a second fresh copy, answer 2: it builds this computer only, and the editor opens.
- [ ] Start it again: it goes straight to the editor.
- [ ] Copy the built folder to a thumbdrive, and from there to the other computer's disk, Linux to Mac or the other way. `sh run.sh` there starts the editor without building.
- [ ] Start a folder from a FAT32 or exFAT thumbdrive on Linux. `run.sh` says to copy the folder to the computer's disk.
- [ ] Copy a newer version's files over an older folder, as the README's "Updating" says. `sh run.sh` offers to update, and afterwards your templates are all there.
- [ ] Look for anything the app or the build left outside the folder: nothing named `oh-brother` or `pip` is new in `~/.cache`, or on a Mac in `~/Library/Caches`.

## New versions

Before a release that changes the check, on each system you can try: Linux, macOS and Windows. These reach GitHub itself. Start with a data folder of its own, such as `sh run.sh --data /tmp/oh-brother-check`, so it asks the question afresh.

- [ ] The chip asks "Check for new versions?". Nothing is sent before it's answered.
- [ ] Answer *Check*. About says "Up to date", or names a newer version. If it says "Couldn't reach GitHub" while online, open `/api/update` in the browser: `error` says why. On macOS, a certificate that can't be checked would point at the bundled Python, as for images from a web address.
- [ ] Where a newer version is named, *What's new* and *How to update* open its release page and the README's "Updating" section.
- [ ] Turn checking off and press *Check now*. It checks once.
- [ ] With the network unplugged, *Check now* says "Couldn't reach GitHub" within about 5 seconds.

## When the printer can't be reached

- [ ] With the printer switched off, *Print* reports "Send failed" within about ten seconds, and the editor keeps working.
