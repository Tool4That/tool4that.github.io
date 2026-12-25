# Notices: parts made by others

Tool4That's own work in this repository is under CC BY-NC-SA 4.0 ([LICENSING.md](LICENSING.md), [LICENSE](LICENSE)). The parts below were made by others. **Tool4That does not relicense them**: Each keeps its own licence or terms, listed here with the notice it needs. Anyone who reuses one of these parts must follow its terms, not Tool4That's. The audit behind this list was made on 2026-12-21; where a source's terms were not read that day, the entry says so.

## Code

| Part | Where | Licence | What it needs |
|---|---|---|---|
| lamejs 1.2.1, a JavaScript port of the LAME MP3 encoder | `chop-lab/index.html`, data block `vendor-lame` | GNU Lesser General Public License, version 3, as its package states; its files ported from LAME allow version 2 (one file: version 2.1) or any later version | Its notices, the LGPL-2.1, LGPL-3.0, and GPL-3.0 texts, and the exact source package are in [chop-lab/third-party/lamejs/](chop-lab/third-party/lamejs/), and Chop Lab's Help links there. The page loads the encoder from its own data block, so anyone may swap in a changed build. |
| tesseract.js 5.1.1, tesseract.js-core 5.1.1, and the English model from @tesseract.js-data/eng 1.0.0, with the libraries built into them (regenerator-runtime, buffer, ieee754, zlib.js, Leptonica, libpng, zlib, IJG libjpeg, libtiff, libwebp, and giflib) | `spend-lens/pfat-offline.html` and `cyber-pug/cyber-pug-photo.html`, data blocks `vendor-*` | Apache-2.0 (tesseract.js, the core, and the Tesseract engine and model), MIT (the model package and several helpers), BSD-2-Clause and BSD-3-Clause, Zlib, the PNG Reference Library License version 2, the IJG licence, and the libtiff licence | Each file carries the full licence texts and copyright notices in a comment at its end. `_headers` makes Cloudflare deliver those two files byte for byte, so the notices arrive unchanged. |
| pdf.js 6.5.438 (pdfjs-dist) with its two image decoders (PDFium's JBIG2 decoder and OpenJPEG) and core-js | `spend-lens/pfat-offline.html`, data blocks `vendor-pdf`, `vendor-pdfworker`, `vendor-jbig`, and `vendor-openjpeg` | Apache-2.0 (pdf.js, and PDFium's decoder with BSD-3-Clause parts), BSD-2-Clause (OpenJPEG and its pdf.js wrapper), MIT (core-js) | The same comment at the end of the file. |
| Octicons "mark-github", the GitHub mark | the "Source on GitHub" link on the hub pages (`GH_MARK` in `build_hub.py`) | MIT, "Copyright (c) 2026 GitHub Inc." | The MIT notice, kept in [licenses/octicons-MIT.txt](licenses/octicons-MIT.txt), because the MIT License asks that its notice travel with every copy. The mark is also a GitHub trademark (see "Names and marks"). |

Loaded at run time, never stored in this repository: PFAT's everyday page (`spend-lens/index.html`) fetches pdf.js 6.5.438 and, after the user agrees, tesseract.js 5.1.1, its core, and the English model from jsDelivr; Maxed & Matched fetches pdf.js 5.6.205 from cdnjs. Those copies come from the CDN under their own licences (Apache-2.0 and the licences listed above).

## Fonts

The PowerPoint brief `cyber/briefs/cyber-start-coaches.pptx` embeds Nunito ("Copyright 2014 The Nunito Project Authors") and Nunito Sans ("Copyright 2016 The Nunito Sans Project Authors"), under the SIL Open Font License, version 1.1. The file's own metadata carries the notices and the full licence, as that licence allows. The fonts stay under it, whatever the slides' licence. No page in this repository embeds a font: The pages use the system's own fonts.

## Text and data

### MITRE ATT&CK

Defense Ladder, the Concept Codex, Record, and Team Roster name about 25 ATT&CK techniques by id and name, with links to attack.mitre.org; the descriptions are Tool4That's own words. MITRE's terms of use (https://attack.mitre.org/resources/legal-and-branding/terms-of-use/, read on 2026-12-21) grant "a non-exclusive, royalty-free license to use ATT&CK® for research, development, and commercial purposes", provided that a copy reproduces MITRE's copyright designation and the licence. They are:

> © 2026 The MITRE Corporation. This work is reproduced and distributed with the permission of The MITRE Corporation.

> The MITRE Corporation (MITRE) hereby grants you a non-exclusive, royalty-free license to use ATT&CK® for research, development, and commercial purposes. Any copy you make for such purposes is authorized provided that you reproduce MITRE's copyright designation and this license in any such copy.

MITRE ATT&CK and ATT&CK are registered trademarks of The MITRE Corporation.

### PowerShell documentation

The Windows Range shows about 10 short `Get-Help` summaries of PowerShell cmdlets in its simulated console. They appear to come from Microsoft's PowerShell documentation (not traced line by line on 2026-12-21). Microsoft publishes that documentation under the Creative Commons Attribution 4.0 International licence (CC BY 4.0, https://creativecommons.org/licenses/by/4.0/, as stated in `LICENSE.md` of https://github.com/MicrosoftDocs/PowerShell-Docs, read on 2026-12-21). Credit: PowerShell documentation by Microsoft and contributors, CC BY 4.0, shortened.

### Language Frames: text under CC BY-SA

Some examples on the ʻŌlelo Hawaiʻi (Hawaiian) page, and the exercises made from them, come from English Wikipedia ("Hawaiian grammar" and "Hawaiian phonology"), English Wiktionary, and Emily A. Hawkins, Hawaiian Sentence Structures (Pacific Linguistics B-61, 1979, open edition). They are under the Creative Commons Attribution-ShareAlike 4.0 International licence (CC BY-SA 4.0, https://creativecommons.org/licenses/by-sa/4.0/), by Wikipedia and Wiktionary contributors and by the author, and each is cited by its source where it is used. They and what is adapted from them stay under CC BY-SA 4.0, not CC BY-NC-SA 4.0. The Language Frames kit counted 158 such entries on the Hawaiian page on 2026-12-21, with 321 strings in Hawaiian. The Wikimedia Terms of Use (https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use, section 7, read on 2026-12-21) ask reusers to credit the authors, say when the text was changed, and share changes under CC BY-SA 4.0 or later.

### Language Frames: quotations not licensed by Tool4That

The ʻŌlelo Hawaiʻi page quotes short sentences, phrases, and words from published lessons and references whose owners reserve all rights. Each is cited where it is used. They remain their owners' property and are not covered by Tool4That's licence or by CC BY-SA. The kit's count on 2026-12-21, in distinct strings of ʻŌlelo Hawaiʻi:

| Source | Strings |
|---|---|
| Ka Leo ʻŌiwi, Pukana 1 to 12, support sheets (ʻAha Pūnana Leo and ʻŌiwi TV) | 141 |
| ʻŌlelo Online, lessons by kumu Kaliko Beamer-Trapp | 148 |
| Ka Wai Ola (Office of Hawaiian Affairs), Haʻawina ʻŌlelo ʻŌiwi: Learn Hawaiian, lessons 1 to 12 | 51 |
| hawaiian-study.info, "Hawaiian Grammar Terminology" | 5 |
| Elbert and Pukui, Hawaiian Grammar (1979), as quoted in LINGUIST List 21.2431 | 1 |
| Pukui and Elbert, Hawaiian Dictionary (1986) | 2 |

### Skilled trades: sources of the courses

The trade courses state each fact in their own words and name its source beside it, with the day the page was read. Most sources are public pages of government and safety bodies. Two are open textbooks, credited here as their licences ask:

| Source | Where it is used | Licence |
|---|---|---|
| B. Phifer, Multimeters 101: Basic Operation, Care and Maintenance and Advanced Troubleshooting for the Skilled Trades (eCampusOntario Pressbooks), chapter "Voltage Tests" | facts in the stop "Opens, shorts, and high resistance" of each trade course | CC BY 4.0 |
| Paul Peter Urone and Roger Hinrichs, College Physics 2e (OpenStax), the sections named beside each fact | facts in the stops on circuits of each trade course | CC BY-NC-SA 4.0 |

The courses restate facts in their own words. A short quotation, where one is used, is marked and named where it stands. Every drawing is Tool4That's own.

### Simulated system output in the labs

To look like real machines, some labs show text that the real systems print. That text belongs to its makers and is not covered by Tool4That's licence:

- Windows Range (`lockdown-range/windows/`): Microsoft's console banners and copyright lines, the `winver` licence paragraph, the stock `hosts` file header, and about 20 lines of the `cmd` help listing.
- Cisco Range (`lockdown-range/cisco-ios/`) and IOS CLI Lab (`net-drills/ios-cli-lab/`): Cisco IOS boot and `show version` banners with Cisco's copyright lines.
- Linux Range (`lockdown-range/linux/`): the version banners of GNU bash and unhide (GPL version 3 or later), of ufw (Canonical), and of Lynis; the one-line NAME of 40 manual pages; and about 35 stock Debian and Ubuntu configuration files with their comments (for example `.bashrc`, `sshd_config`, `login.defs`, the PAM files, and `sudoers`), shortened. Each stays under the licence of the package it comes from (for example the GPL for bash, the OpenSSH licence for `sshd_config`, and the ISC-style licence for sudo); those licences were not checked file by file on 2026-12-21.

### Names, numbers, and facts

These sources are named, cited, or linked, and their facts are used, but no text of theirs is copied beyond names, numbers, and short titles:

- NIST publications (SP 800 series, the Cybersecurity Framework, the NICE Framework): NIST's copyright page (https://www.nist.gov/oism/copyrights, read on 2026-12-21) says its information "may be distributed or copied" and asks for credit.
- The CIS Critical Security Controls (8 control titles, mapped to course areas) and CIS Benchmarks (recommended values as facts). CIS's FAQ (https://www.cisecurity.org/controls/cis-controls-faq, read on 2026-12-21) says "the CIS Controls are free to use by anyone to improve their own cybersecurity", and CIS lists the free CIS Benchmark PDFs under CC BY-NC-SA 4.0 (https://www.cisecurity.org/terms-and-conditions-table-of-contents). CIS Controls and CIS Benchmarks are trademarks of the Center for Internet Security.
- The OWASP Top 10 and the OWASP Cheat Sheet Series (category ids and names, and links). The OWASP Top 10 is under CC BY-SA 4.0 (`LICENSE` of https://github.com/OWASP/Top10, read on 2026-12-21).
- DISA STIGs, CISA advisories and the Known Exploited Vulnerabilities catalog, CVE ids (most are made-up CVE-2099 ids), RFCs, ISO/IEC 27001 and 27002, PCI DSS, and certification names (CompTIA, Cisco, ISC2, and GIAC): names, ids, and facts only.
- Vendor documentation (Microsoft Learn, Cisco, Debian, Ubuntu, FreeBSD, OpenBSD, illumos, openSUSE, Oracle, and man7.org manual pages): links with their titles. The command explanations are Tool4That's own words.
- Bloom's revised taxonomy: its six level names give the courses their structure.
- US government figures in Maxed & Matched and PFAT (IRS contribution limits, DFAS pay tables, and TSP rules): facts, with links to the agencies.

## Pictures

The site's pictures are drawn by its own code (inline SVG and emoji in the system font) or made from its own pages: `og-image.png` from `design/og-hub.html`, Maxed & Matched's preview image from its own build, and the screenshots in the Cyber Start briefs, which show Tool4That's own pages. Two exceptions:

- The Windows Range draws small likenesses of the Windows and Microsoft Edge logos and the User Account Control shield to make its simulated desktop look real. Those marks belong to Microsoft and are not covered by Tool4That's licence.
- The four small icons on slide 2 of the coach brief (a lock, a cloud, a graduation cap, and a wrench) have a source the repository does not record.

## Names and marks

Microsoft, Windows, PowerShell, Microsoft Edge, Cisco, IOS, Packet Tracer, Ubuntu, Canonical, Linux Mint, Debian, FreeBSD, Linux, GitHub, MITRE ATT&CK, CIS Controls, CIS Benchmarks, OWASP, CompTIA, Security+, CCNA, and the other names the tools mention are trademarks of their owners. Tool4That uses them only to name what it teaches. The cybersecurity tools are unofficial training, independent of and unendorsed by the makers of the systems they name, and Maxed & Matched is not affiliated with or endorsed by DFAS, the Federal Retirement Thrift Investment Board, or DoD. A licence to Tool4That's work grants no right to anyone's trademark.
