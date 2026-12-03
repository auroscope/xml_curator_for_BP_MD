# xml_curator_for_BP_MD

For General Practice administrators and IT support staff.

Review and curate patient EHR XML exports (Best Practice `BPSEHRV2` and MedicalDirector `<PATIENT>` exports) before
importing them into Best Practice:

- **View** every attached document, delete what isn't needed, and edit document details (date, sender, recipient,
  category, subject) where needed.
- **CDA documents** (e.g. hospital discharge summaries) are shown as their own bundled XSLT stylesheet lays them out,
  applied in a separate process with no file or network access; without a usable stylesheet, as plain sections.
- **Shrink** bloated PDF and RTF files by up to 90% without loss of readability, document by document or in bulk
  (with a final review before anything is changed).
- **Convert TIFF, BMP and JPEG scans** (including multi-page TIFFs) into much smaller PDFs.
- **Remove pages** from a PDF (blank pages, fax cover sheets, another patient's page), picked from thumbnails.
- **Compress a single PDF, RTF, TIFF, BMP or JPEG file** on its own (no XML needed) and download the smaller version.
- **Check and repair** an export that is not well-formed XML (cut off part-way, stray characters, broken tags), with a
  report of what is wrong and where, before anything is opened.
- **Install** with the included scripts on an existing Ubuntu host, or in a Windows WSL2 virtual machine using
  PowerShell.

## Runs entirely on your local computer or a host on your LAN

xml_curator_for_BP_MD is installed and run locally. It is **not a cloud service**: "uploading" a file means sending it
from your browser to the app on your own machine, where it is stored in the app's `data/` folder (XML exports until
you remove them from the start page; single PDF/RTF files for 24 hours).

- **Works offline.** Installing needs an internet connection once (to download packages). After that the app needs no
  internet connection, and can be used in a browser on the same computer with the machine disconnected from any
  network. Install with `--local-only` (see [Setup](#setup)) to make it reachable from that computer alone; by default
  it can also be reached from other computers on your network.
- **No accounts, analytics or telemetry.** It sends nothing anywhere and loads nothing from the internet; all its
  scripts, styles and libraries are served by the app itself.
- **The one optional exception is OCR.** By default text is read from scans with Tesseract on the same machine. It can
  instead use a [liteparse](#ocr-engines) service that you run and configure, which then receives the PDFs to read
  (`CURATOR_OCR=tesseract` keeps OCR on this machine even when a liteparse service is available).

## How files are handled

- **The uploaded XML is never modified.** It is stored read-only (`data/sources/<workspace>/`, mode 0444).
- Every edit goes to a **working copy** (`data/working/<workspace>/`), which is what you download
  ("Download curated XML" → `<name>_curated_DDMMYYYY.xml`, dated the day of download).
- Edits are **byte-level splices**: the XML is never re-serialised. Only the changed elements' bytes change;
  the encoding, declaration, BOM, whitespace and everything else stay identical to the original.
- Saves are atomic (temp file + rename) under a file lock, and the result is re-parsed before it is written.
- Every change is recorded in a change log (viewable, and downloadable as CSV/JSON, or as a **PDF** to file alongside
  the curated XML, e.g. by importing it into the patient's record: it lists the patient, original and curated files and
  sizes, a summary and every change in effect, and the full history). Deleted documents can be
  restored individually from the original, and **Reset** restores the whole working copy.
- **Uploads that are not well-formed XML** get a file health report and, where possible, a repaired copy; nothing
  is opened until you choose to. See [Files that are not well-formed XML](#files-that-are-not-well-formed-xml).
- **Single PDF/RTF files** (start page, second tab) are kept apart from the XML exports, in `data/files/`. The
  uploaded file is not changed: each option is a new file that you download. See
  [Compressing a single PDF or RTF file](#compressing-a-single-pdf-or-rtf-file).

## Status

| Phase | Scope | State |
|---|---|---|
| 1 | Workspaces, safe save, document list and viewer (both formats), delete/restore, change log | done |
| 2 | Document metadata editor: date, from, to, category, subject (MedicalDirector: kept in sync with the document-handling record) | done |
| 3 | Shrink tabs: Original / Strip images / Compressed scan, background pre-compute of scans > 500 KB | done |
| 4 | Text-only tab: OCR (Tesseract, or liteparse when available), editable text, transcription footer, searchable compressed scans | done |
| 5 | Clinical summary (demographics, allergies, history, medications, immunisations, measurements, visits, results, reports, letters) with delete/restore, and trend charts | done |
| 6 | Review queue, bulk actions, duplicate detection | done |
| 7 | Single PDF/RTF file compression, upload progress bars, live progress on the shrink tabs | done |
| 8 | Upload checks: only BP and MedicalDirector exports; health report and repair for files that are not well-formed XML | done |
| 9 | TIFF, BMP and JPEG scans (multi-page TIFFs included) converted to compressed PDFs, one by one, in bulk and as single files | done |
| 10 | Removing selected pages from a PDF, in a document or a single file | done |

## Files that are not well-formed XML

An upload is accepted only if it is well-formed XML whose top element is `<BPSEHRV2>` (Best Practice) or `<PATIENT>`
(MedicalDirector). Other XML is refused with a message. A file that is not well-formed XML (for example an export
that was cut off, or a file edited by hand) is not refused: it is held, and a **File health** page shows what is
wrong, the line and the text around it, and what can be repaired. The file stays listed on the start page until it
is repaired or removed, for `CURATOR_FILE_KEEP_HOURS` (default 24).

Repairs come in two tiers. Safe repairs are applied first; best guesses only when the safe repairs are not enough.

| Tier | Problem | Repair |
|---|---|---|
| safe | Invalid UTF-8 in a file that says it is UTF-8 | each invalid byte read as Windows-1252 (é, curly quotes, …) |
| safe | A bare `&` or a `<` that does not start a tag, in text | written as `&amp;` / `&lt;` (CDATA sections and comments are left alone) |
| safe | An HTML entity XML does not know, e.g. `&nbsp;` | written as a character reference (`&#160;`), the same character |
| safe | A tag that lost its `<` or `>`, e.g. `<LASTDATE2020-03-04</LASTDATE>`, `<Practice` + newline, `/SUBJECT>` | the character put back where the element's own name shows it belongs (its end tag, the open element, or the next tag) |
| safe | The file stops part-way through | the half-written last record (e.g. a `Document`) is dropped and the open sections closed; everything before it is unchanged. Not repaired when it stops before the end of the patient's demographics: a copy with none or only some of them must not be imported |
| best guess | An end tag that lost its `/` (`<A>x<A>`) | the `/` put back; never for `<A><A>` straight after each other, which BP uses for a section holding records |
| best guess | An element that was never closed | closed after its own text when it holds text and then elements, else just before its parent closes |
| best guess | A closing tag with no opening tag | removed |
| best guess | Content after the end of the export | removed |

Anything else (for example a tag with the same attribute twice, or two damaged tags right next to each other) is
reported but not repaired; export the patient
again, or fix the file by hand at the place shown. Best-guess repairs need a ticked confirmation, because a wrong
guess can put a field in the wrong record. The repaired copy can be downloaded and checked first.

**Repair and open** makes the repaired copy the workspace's original (read-only, and what **Reset** returns to), keeps
the upload as it was in `data/state/<workspace>/unrepaired/` (downloadable from the start page), and records every
repair in the change log and its PDF.

## Document details (metadata)

| Field | Best Practice document | BP investigation | BP outgoing letter | MedicalDirector document (all parts + handling item) |
|---|---|---|---|---|
| Date | `CORRESPONDENCEDATE` | `REPORTDATE` | `CORRESPONDENCEDATE` | `DOCDATE` + `ITEM/DOCUMENT_DATETIME` (time part kept) |
| From | `CONTACTNAME` | `PROVIDERNAME` | — | `ITEM/DOCUMENT_FROM` (the sender) |
| To | — | — | `CONTACTNAME` | `DOCTORNAME` + `ITEM/DOCUMENT_TO` |
| Category | `CATEGORY` | — | — | `DOCTYPE` + `ITEM/DOCUMENT_TYPE` |
| Subject | `SUBJECT` | `TESTNAME` | `SUBJECT` | `DOCTITLE` + `ITEM/SUBJECT` |

Only fields whose value changed are written. A second copy (the MedicalDirector `DOCUMENTHANDLING/ITEM`) is
updated only when it currently agrees with the document (ignoring case); a copy that already disagreed keeps
its own value. "Type" is the file format and is read-only. In MedicalDirector exports `DOCTORNAME` is the
practice doctor the document was addressed to, not its author.

## Working through a large file

- **Queue:** the shrink screen shows *PDF n of N* (ordered by size in the original upload, largest first) with
  ◀ / ▶ and **Save & next** on every tab, which saves and opens the next PDF not yet shrunk. The header shows
  the running total (original → working copy).
- **Bulk** page: one click applies **Strip images** to every text-layer PDF whose text verified identical with no
  warnings, and another applies **Compressed scan** to every scan (after ticking that black-and-white copies are
  acceptable). **Scanned images to PDF** (TIFF, BMP, JPEG) has its own card with two choices for the same images: *same pixels* (every
  scan) or *black and white* (scans without colour, after the same tick); Compressed scan counts PDFs only. Only
  options that save at least 10% qualify; everything else (warnings, mixed pages, small
  savings) is listed for review one by one. **Text only** is never applied in bulk. Opening the page prepares the
  options for every PDF in the background (OCR included) and shows progress. Each bulk change is logged per
  document (marked *bulk*) and can be restored individually.
- **Duplicates:** documents whose files are byte-for-byte identical (content of at least 64 bytes; every part must
  match) are badged *duplicate* in the document list and grouped on the Bulk page, where the copies after the
  first are pre-ticked for deletion. Their details can differ, so the groups show them side by side.

On the 81 MB MedicalDirector sample, the two bulk actions take the file from 81.5 MB to 18.4 MB, leaving 8 PDFs
for review and 9 duplicate groups (2.4 MB) to check.

## Summary and charts

**Summary** shows every clinical section of the export in collapsible cards, each row with a checkbox:
demographics, allergies & reactions, past history, current and past medications, immunisations,
measurements & observations, visits (RTF notes as text), atomised results (abnormal flags highlighted), text
reports and outgoing letters. Selected rows are deleted from the working copy in one step and listed under
their section with **Restore**. To tick a run of rows, tick the first, then **Shift-click** the last (or move to it
with Tab and press **Shift+Enter**): every row between them in that section takes the first row's state, so the
same works for unticking. Enter alone ticks or unticks the focused row.

| Section | Best Practice | MedicalDirector |
|---|---|---|
| Allergies | `Reactions/Reaction` | `REACTIONS/ALLERGY` (+ free-text `ADDITIONAL_DEMOGRAPHICS/ALLERGIES`, `WARNINGS` shown as a note) |
| Past history | `PastHistory/Condition` | `PMH/PMHITEM` |
| Medications | `CurrentRx/Medication` (RXSTATUS 1/2 current) | `RX/RXITEM` (names from `SCRIPTS`; `CEASED_DATE` = past) |
| Immunisations | `Immunisations/Immunisation` | `IMM/IMMUNISATION` |
| Measurements | `Observations/Observation` | `MEASURES/MEASUREMENT` |
| Visits | `Visit` | `PROGRESS/VISIT` |
| Results | `InvestigationValues/Result` | `ATOM/RESULT` |
| Reports | `Investigation` without attachment (RTF) | `IX/RESULT` (header + RTF), now also in the document viewer with editable details |

Each section shows the space it takes in the XML next to its count; **Everything else** (hover: its largest parts) and
**Whole file** close the list, so the figures add up to the file's size.

**Other data** (Best Practice) lists the parts of the export that are not summarised above, each with its count and
size; its rows load when a section is opened, and hovering over a row shows all its fields (defaults left out):

| Section | Export | Can be deleted |
|---|---|---|
| Prescriptions written (script history) | `Prescriptions/Prescription` with its `ScriptItems/ScriptItem` (joined on `SCRIPTID`) | yes: a script and its items together; *tick entries dated up to* a date helps select old ones. Current medications are a separate section and are not affected |
| Pathology & imaging requests | `Requests/Request` | yes |
| Care plans (EPC), Reminders & recalls, Actions | `EPCReports`, `Reminders`, `Actions` | yes |
| Visit measurements (parameters) | `Parameters/Parameter` | no, listed only: entries without a value are shown grey; they add nothing on import, and are kept so the file stays as BP wrote it |
| Reasons for visit | `ReasonForVisit/Reason` (dated from its visit) | no, listed only: each belongs to a visit |

Clinical items are only deleted or restored, never edited, so each is identified by a hash of its exact bytes,
which is the same in the original and the working copy. MedicalDirector pathology reports are linked to their
`DOCUMENTHANDLING` item by `PATHOLOGY_ID`; a report that shares its GUID with an attached scanned document leaves
that item to the document.

**Charts** plot measurements (blood pressure as systolic + diastolic, pulse, weight, height, BMI, temperature,
SpO₂, …) and the pathology results whose LOINC codes BPSXMLViewer charted, with the most common normal range
shaded. One-off unusual measurements are listed but not charted. Charts print one per block. Chart.js 4.4.1 (MIT) is
bundled in `static/vendor/`, so charts work offline.

## Shrinking PDFs

Every PDF has a 🗜 icon (list) / **Shrink…** button (viewer) that opens a tabbed screen with the document's
details and one tab per option, each showing the resulting size in the XML and its own Save button.
**Cancel** returns to the document list without changing anything.

While the options are being prepared, each tab shows what is happening, with a bar where the count is known
(e.g. *Rendering the pages 120 / 338*, *Reading the text (OCR) 40 / 338*). Tabs fill in as their options finish,
without reloading the page, so the preview of a large original is not downloaded again.

| Option | For | How | Check |
|---|---|---|---|
| Original | all | Keeps the PDF; Save writes only the details | — |
| Strip images | PDFs with a text layer | pikepdf removes image-drawing operators and images (pages, forms, tiling patterns); embedded TrueType fonts are subset to the glyphs used, keeping glyph ids | Words compared with the original; font subsetting kept only if every page renders pixel-identical |
| Compressed scan | scans | Ghostscript renders greyscale, thresholded to black and white (no dithering), stored as CCITT G4 via img2pdf. Each page is made two ways and the smaller kept: slightly smoothed first (shading and paper grain no longer become speckle), or at 80% of the scan's resolution (never below 120 dpi). Pages that are already black-and-white images are only thresholded | Visual: compare the preview with the original |
| Compressed scan | PDFs with a text layer (incl. OCR'd scans, e.g. Acrobat "Paper Capture") | Images re-encoded without colour: black-and-white content (text fragments, signatures, scanned areas) as 1-bit images up to 300 dpi, photos and shaded images as 150 dpi greyscale; text untouched; fonts subset as above | Words compared with the original |

### TIFF, BMP and JPEG scans

Early scanners stored documents as TIFF (often several pages in one file) or BMP images, frequently without any
compression: a one-page letter can take 25 MB. Later scanners and cameras saved JPEGs, often greyscale or colour
pictures of text pages. These get the 🗜 icon too, and every option turns the image into a PDF. Images are turned
upright as their EXIF orientation says. Multi-page TIFFs keep all their pages, each at its size on paper (from the image's resolution; when the file
records none, or an implausible one, the page is sized as A4).

| Option | How | Check |
|---|---|---|
| PDF (lossless) | the same pixels: black-and-white pages as CCITT G4 (fax compression), others losslessly (PNG/Flate); colour pages whose pixels are all grey stored as greyscale. A JPEG is copied into the PDF unchanged (it is already compressed, so this is rarely smaller and is then not offered) | every page decoded from the PDF and compared with the image, pixel by pixel; for a JPEG, its bytes compared |
| Compressed scan | black and white, as for a scanned PDF | visual; warns when a page is in colour (e.g. a photo) |
| Compressed (keeps colour) | greyscale and colour pages as JPEG at up to 200 dpi; black-and-white pages kept exactly | visual |
| Text only | OCR, as for a scanned PDF | as for a scanned PDF |

The image-based options get an invisible OCR text layer, so they are searchable. A file whose pages are all black
and white already is offered only as PDF (lossless), the smallest exact copy. When an option is saved, the file
type and file name change to PDF as well (`.tif`, `.bmp`, `.jpg`, `.jpeg` become `.pdf`): BP `DocType` (keeping its width, e.g. `PDF `), `FileName` and the name
inside its ZIP wrapper; MedicalDirector `FILENAME` (keeping its case, e.g. `SCAN.PDF`). **Restore** brings the
image back with its own type and names. The change log records e.g. *TIFF converted to PDF*.

As a guide, a 3-page uncompressed 300 dpi TIFF (36 MB) becomes 1.6 MB as PDF (lossless); a 10-page noisy greyscale
scan (87 MB) becomes 54 MB lossless, 5 MB keeping greys, or under 1 MB in black and white; a 150 dpi greyscale JPEG
of a letter (400 KB) becomes about 20 KB in black and white.

### RTF documents

RTF letters and documents that contain pictures (files, or letter text in BP outgoing correspondence) get the 🗜
icon too. Most of their size is usually pictures stored far larger than they are shown (e.g. a 1 MB JPEG shown as
an 8 x 1 cm letterhead, or an uncompressed 150 KB bitmap logo shown 3 x 3 cm). The result is always still RTF.

| Option | How | Check |
|---|---|---|
| Compress pictures | each raster picture (JPEG, PNG, bitmap) re-saved at its displayed size at 150 dpi, as PNG or JPEG, keeping its displayed size; WMF/EMF vector pictures kept, except a WMF that only wraps one bitmap (common for letterhead bands and logos), which is compressed as that bitmap; Word's ignorable housekeeping blocks (theme data, revision tables, …) dropped | text identical; preview |
| Remove pictures | every picture removed, with Word's shape/fallback wrappers | text identical; warns that pictures might be clinical content |

RTFs are shown as LibreOffice renders them (HTML with pictures; **Page view** gives the exact printed layout as PDF),
cached by content. Text-style reports laid out with `|` separators and no pictures keep the text view, which turns
them into tables. The Bulk page has a **Compress RTF pictures** action; removing pictures is never done in bulk.
LibreOffice (`soffice`) is needed for the rendering; without it RTFs fall back to the text view.

### Text only

The fourth tab replaces the PDF with a plain, reflowed text PDF (A4, proportional font) holding only the text:

- **Source of the text:** the PDF's own text layer when it has one; otherwise OCR (for mixed PDFs, OCR for the
  scanned pages only). The initial text joins the lines of each paragraph; short lines (addresses, headings),
  list items and table rows (lines with wide gaps, set in a monospaced font scaled to fit) stay on their own lines.
- **Editing:** the text box is exactly what will be printed. **🖼 Original** opens the original in one reusable
  window to check against; the preview updates as you type; unsaved edits are kept as a draft in the browser;
  **Reset** returns to the original text.
- **Footer:** every page carries a notice, e.g. *"Text transcribed by OCR (liteparse 2.15.1) from the original
  scanned document (3.7 MB, 4 pages) on 09/10/2026. Images removed; the text was reviewed and edited."*
- **Check:** the built PDF must contain every character of the text in order, and every character must have a
  glyph in the font; otherwise saving needs an explicit confirm. Word-processor symbol bullets (private-use
  codes) are shown and printed as "•".
- **Size:** text that fits the Western character set uses the PDF base fonts (not embedded), typically
  3–20 KB a document; other text uses embedded DejaVu fonts.
- **Audit:** the saved text is kept in `data/state/<workspace>/texts/`, and the change log records the engine
  and how many words were edited.

Compressed scans also get an invisible OCR text layer (a few KB a page), so they stay searchable.

### OCR engines

| Setting (`CURATOR_OCR`) | Behaviour |
|---|---|
| `auto` (default) | liteparse if `CURATOR_LITEPARSE_URL` (default `http://localhost:5004`) answers `GET /health` with `status: ok`, else Tesseract |
| `tesseract` | always Tesseract (built in; pages rendered at the scan's resolution, 200–300 dpi) |
| `liteparse` | always liteparse; fails if it is not reachable |

The app only calls liteparse's existing `GET /health` and `POST /parse`. The engine in use is shown on the
start page.

Ghostscript is not used to rewrite PDFs that have a text layer: its pdfwrite drops the Unicode mapping of
ligature glyphs, so "examination" would extract as "examina on". Options with warnings (text differences,
pages whose content may be an image, no saving) need "I have checked the preview" ticked before Save.

Candidates are cached per document payload (`data/state/<workspace>/shrink/`), so they can never be applied to
a document that changed after the preview. After upload, scans of 500 KB or more are prepared in the
background, largest first; everything else is prepared when opened.

## Removing pages from a PDF

Every PDF (including a TIFF/BMP/JPEG already converted to PDF) has a **✂ Pages…** button in the viewer. It shows a
thumbnail of every page (drawn as you scroll; click one to open it full size) with a tick box; the bar at the foot
shows which pages are ticked and about how much removing them saves, and **Remove ticked pages** asks before it
removes them. At least one page must remain (to remove a whole document, delete it).

- Only the ticked pages go: everything else in the PDF is kept as it is, and the bytes only those pages used are
  freed. Bookmarks that pointed at a removed page are dropped.
- The change log records which pages were removed (e.g. *pages 3, 4 and 11 of 12 removed*), the document is badged
  *edited*, and the PDF log lists it. **Restore** brings the document back with all its pages.
- A digitally signed PDF gets a warning: its content is kept, but the signature no longer verifies. Password-protected
  PDFs cannot be changed.
- It works in either order with Shrink: after pages are removed, the shrink options are prepared again.

On the single-file tab, a PDF has **✂ Remove pages…**: the result is a new file (`<name>_pages_removed.pdf`, listed
under Recent files), which can be downloaded or compressed further; the uploaded file is kept as it was.

## Compressing a single PDF or RTF file

The start page has two tabs: **XML exports** (the default) and **Single PDF, RTF or image file**. Both upload by drag and
drop (or by choosing a file) with a progress bar.

The second tab is a convenience for any one PDF, RTF, TIFF, BMP or JPEG file, with no XML involved, e.g. a large scan to be emailed
or imported elsewhere. It offers the same options as the shrink screen, on tabs with previews and the same
progress display, and each tab has a **Download** button. Downloads are named after the original, e.g.
`<name>_compressed.pdf`, `<name>_no_images.pdf`, `<name>_text_only.pdf` or `<name>_no_pictures.rtf`; a TIFF or BMP
converted losslessly downloads as `<name>.pdf`. The text-only version can be edited before download.

- Only PDF, RTF, TIFF, BMP and JPEG files are accepted, checked by their content rather than their name.
- Uploaded files are kept in `data/files/` and removed 24 hours after upload (`CURATOR_FILE_KEEP_HOURS`), or
  straight away with **Delete**. Recent files are listed on the tab so they can be reopened.

## Setup

### Install options

| Your situation | Use | What it does |
|---|---|---|
| **Windows 11 PC, no Linux set up yet.** You want the app in its own isolated Linux VM. | [`install_scripts/create_xml_curator_wsl2_vm.ps1`](install_scripts/create_xml_curator_wsl2_vm.ps1)<br>Guide: [`readme_create_xml_curator_wsl2_vm.md`](install_scripts/readme_create_xml_curator_wsl2_vm.md) | Builds a **new** hardened WSL2 Ubuntu instance (SSH, fail2ban, mirrored networking), installs the app with `install.sh` as the `xml-curator` service, and creates the Windows and Hyper-V firewall rules for the app and SSH. The one-stop option for Windows. |
| **An Ubuntu system already exists** (bare metal, VM, cloud, or a WSL2 Ubuntu you set up). | [`install_scripts/setup_xml_curator.sh`](install_scripts/setup_xml_curator.sh) | Run as a normal sudo user. Checks the port is free, clones the repo to `~/xml_curator_for_BP_MD`, runs `install.sh` (dependencies, `.venv`, service running as you, starts at boot) and opens the port in `ufw`, for your local network only or from anywhere (you choose). Re-run it to update. It does **not** harden the operating system or SSH. |
| **Windows 11 PC, you want a hardened Ubuntu WSL2 VM with SSH but not the app** (yet). | [`install_scripts/create_wsl2_ubuntu_sandbox.ps1`](install_scripts/create_wsl2_ubuntu_sandbox.ps1)<br>Guide: [`readme_wsl2_ubuntu_sandbox.md`](install_scripts/readme_wsl2_ubuntu_sandbox.md) | Builds a **new** hardened WSL2 Ubuntu instance with no application. You can then run `setup_xml_curator.sh` inside it. |
| **You already have the repository on Debian/Ubuntu.** | [`install.sh`](install.sh) (below) | Installs the dependencies and, with `--service`, the service. Used by the other scripts. |
| **Another operating system, or by hand.** | [Manual setup](#manual-setup) below | Step-by-step commands. |

The PowerShell scripts run from an **elevated (Administrator)** Windows PowerShell 5.1, are interactive (instance name,
ports, user, password, firewall scope; passwords are never stored), create a **new** WSL instance and never modify an
existing one, and check Windows 11 22H2+ and WSL 2.4.4+ first (offering to install or update WSL; a reboot may be
needed). They need only the script file itself. If a script was downloaded, unblock it first with
`Unblock-File .\<script>.ps1`. To run one from a desktop shortcut as Administrator, see
[`win_powershell_shortcut_how-to.md`](install_scripts/win_powershell_shortcut_how-to.md).

Windows (new isolated VM with the app), from an elevated PowerShell in the folder holding the script:

```powershell
powershell.exe -NoExit -ExecutionPolicy Bypass -File .\create_xml_curator_wsl2_vm.ps1
```

Existing Ubuntu system, as your normal sudo user (not root):

```bash
curl -fsSLO https://raw.githubusercontent.com/auroscope/xml_curator_for_BP_MD/main/install_scripts/setup_xml_curator.sh
less setup_xml_curator.sh          # read it first
chmod +x setup_xml_curator.sh && ./setup_xml_curator.sh
```

**Before you run them:** read the scripts first (they install software, create users and change firewall rules). This
application handles patient health data: when asked who may reach it, choose **local network only** unless you have a
specific reason not to, and keep the host on a trusted network. On Windows, WSL stops an idle instance, which takes the
app offline; the VM script can create a scheduled task that keeps it running (see its guide).

### install.sh

On Debian / Ubuntu, the installer does everything (it asks before changing anything):

```bash
git clone https://github.com/auroscope/xml_curator_for_BP_MD.git
cd xml_curator_for_BP_MD
./install.sh --service          # or ./install.sh without --service to start it by hand
```

It installs the system packages with apt (Ghostscript, poppler-utils, Tesseract with English, DejaVu fonts,
LibreOffice Writer, Python 3 venv/pip), creates `.venv` with the Python packages from `requirements.txt`, checks the
installation and, with `--service`, runs the app as the systemd service `xml-curator` (port 5008, starts at boot).
Options: `--port N`, `--local-only` (listen on 127.0.0.1: usable from this computer only), `--user NAME`,
`--name NAME` (service name), `--no-apt` (install system packages yourself), `--no-libreoffice` (RTFs shown as
text), `--yes`, `--dry-run`; see `./install.sh --help`. It is safe to run again to update everything.

The installer downloads each dependency from its usual source (apt repositories, PyPI); nothing third-party is
included in this repository. Dependencies and their licences: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

<a id="manual-setup"></a>
Manual setup elsewhere: install Python 3.11+, Ghostscript, poppler-utils, Tesseract (+ English data) and optionally
LibreOffice, then:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py                 # dev server on http://localhost:5008
```

For production, `deploy/xml-curator.service` is an example systemd unit (gunicorn, port 5008). After pulling new
code: `sudo systemctl restart xml-curator`; status and logs: `systemctl status xml-curator`,
`journalctl -u xml-curator -f`.

Settings (environment variables): `CURATOR_DATA` (data directory, default `./data`), `PORT` (dev server,
default 5008), `CURATOR_HOST` (dev server address, default `0.0.0.0`; `127.0.0.1` = this computer only), `CURATOR_MAX_UPLOAD_MB` (default 500), `CURATOR_SECRET` (session key; otherwise generated in
`data/.secret_key`), `CURATOR_OCR` / `CURATOR_LITEPARSE_URL` (see OCR engines), `CURATOR_FILE_KEEP_HOURS`
(how long single files for `/file_compress`, and uploads waiting for repair, are kept; default 24).

## Tests

```bash
.venv/bin/python -m pytest -q
CURATOR_REAL_TESTS=1 CURATOR_SAMPLES_DIR=/path/to/exports .venv/bin/python -m pytest -q   # also real exports (slow)
```

Test fixtures are synthetic; no patient data is committed. `data/` and all `*.xml` files are git-ignored.

## Layout

```
app.py                  Flask routes
curator/xmlstore.py     byte-offset XML index and splice edits
curator/workspace.py    sources / working copies / locking / atomic save / change log / uploads held for repair
curator/xmlhealth.py    health check and repair of uploads that are not well-formed XML
curator/documents.py    document records for both export formats, delete and restore
curator/render.py       showing a document part in the browser
curator/pdfops.py       PDF analysis, strip images, compress, font subsetting, payload encoding
curator/shrink.py       shrink candidates (cache, background jobs, pre-compute)
curator/filecompress.py single PDF/RTF files compressed on their own (start page, second tab)
curator/ocr.py          Tesseract / liteparse OCR
curator/textpdf.py      initial text (reflow), text-only PDF, verification, hidden text layer
curator/clinical.py     clinical sections, demographics and chart series for both formats
curator/rtfops.py       RTF pictures: find, compress, remove; text verification
curator/imageops.py     TIFF/BMP/JPEG scans to PDF: lossless (verified), JPEG, page sizes
curator/pdfpages.py     removing pages from a PDF: page sizes, thumbnails, removal, bookmarks
curator/officeconv.py   LibreOffice conversion (RTF -> HTML / PDF), cached
curator/msgfile.py      Outlook .msg reader
install.sh              installer for Debian/Ubuntu (dependencies, .venv, systemd service)
install_scripts/        Windows WSL2 provisioning (PowerShell), Ubuntu setup script, and their guides
templates/, static/     UI
tests/                  pytest suite
```

## License

MIT
