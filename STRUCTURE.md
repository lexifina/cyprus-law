# Structure

| Folder | What it holds |
| --- | --- |
| `Σύνταγμα/` | The Constitution of the Republic of Cyprus, 1960, one file per article (`art-146.md`), annexes `annex-NN.md` |
| `κεφάλαια/<Κεφ.>-<τίτλος>/` | A Cap. law of the 1959 revised edition, e.g. `κεφάλαια/154-ποινικός-κώδικας/` (Cap. 154) |
| `νόμοι/<έτος>/<αριθμός>-<τίτλος>/` | A law by its year and number, e.g. `νόμοι/2017/050(Ι)-περί-γάλακτος-σύναψη-συμβάσεων-για-παράδοση-νωπού-γάλακτος/` (Ν. 50(Ι)/2017) |
| `κανονισμοί/<έτος>/<αριθμός>-<τίτλος>/` | A regulatory administrative act (Κ.Δ.Π.) by its year and number |

Each folder holds one file per section or article (`art-012.md`; `art-005-α.md` is section 5Α), schedules
(`schedule-1.md`), the title and preamble (`preamble.md`) and a `README.md` with the source. No folder holds more
than 1,000 entries.

The acts that came from CyLaw (the Constitution, the Cap. laws and five numbered laws) hold consolidated versions,
one commit per amending law. The texts that came from the Official Gazette hold each law or Κ.Δ.Π. as enacted or
made: an amending law is its own folder, not applied to the law it amends.

## Dates

Each version is one commit, dated 12:00 Asia/Nicosia on the day it took effect, which its `In-force:` trailer
repeats; `In-force-basis:` says where that day comes from:

- `commencement-provision`: the day the text itself names (`(retrospective)` where it is deemed to have taken effect
  earlier; `(publication)` where it says it takes effect on publication);
- `gazette-publication`: the day the text was published in the Official Gazette, where it names no other day (a law
  takes effect on publication unless it provides otherwise: Interpretation Law, Cap. 1, s. 7).

`Published:` gives the Gazette day and issue, read from the Gazette page heading, or else from the FAOLEX record.
Texts brought into force by a later decision or notice, or only in part, texts without a sourced day, scans without
a real Greek text layer (no OCR is run) and texts whose sections could not be split cleanly are held back. No date in
this repository is the day we downloaded anything.
