# Betilla archive compatibility and header-only audit (2026-12-15)

The supplied archive named sdf-A-0233.sdfdata is 50,599,645 bytes,
SHA256 90890269cb3be9dbede709a43c7a5fd096a6954195b10337e905499308025028.
It begins with the BERG v43 header and contains Zstandard frames, but its
layout does not match the existing WEST TOC. The TOC references 21 chunks
in part 233, with a maximum required extent of 50,939,510 bytes. Twenty
fit inside the uploaded file; all twenty fail sampled codec-19 frame
boundaries. The last exceeds the file size by 339,865 bytes. Even the first
chunk, starting at offset 8, disagrees at its second page: the TOC expects
a frame at 41164, but the actual second frame starts at 38226. The issue
is therefore not explained by a truncation at the end alone. No conclusion
about which release/region produced this archive; it may be a different
build or damaged. Do not repair by scanning for alternate offsets.

Betilla body and hair use parts 62 + 233. Both part-62 metadata chunks
fully decode (610936 and 593758 bytes). The corresponding geometry chunk
starts at 33124593 and 38781306 in part 233, neither a frame boundary.
Strict extraction fails with not exactly one Zstandard frame for each.
The valid model metadata prefixes parse via headers(declared_size=...),
without claiming geometry decoding:
- Both MMB24, 220 unique bone names, identical named parents.
- All 220 bones shared, 195 local matrices elementwise equal; maximum
  absolute element difference 1.9539925233402755e-14.
- Body 15 mesh headers, hair 1; auxiliary records differ (body 1152 bytes,
  hair 7536 bytes). Identical hierarchy is not proof of inverse-bind or
  deformed geometry parity.
- Source chr_betilla_01_visuals graph has exactly one assembly choice and
  references all 16 section names, including body/roots/leaves low variants.
- Before patch, both models show ready and are auto-selected. After patch,
  both show archive mismatch, mismatched_parts=[233], and no default
  assembly is selected. Part 62 is not implicated.

## Change

Catalog inspection now checks codec-19 page coverage and samples first two
and last compressed frame headers for required, present, in-range chunks.
Raw pages and optional/non-required texture chunks are excluded from frame
probes. Missing and mismatched parts remain separately reported. Readiness
is preliminary; no replacement offset search, decompression bypass, or
change to strict extraction. This is headless archive admission, separate
from PR #8 visibility work.

## Local acceptance

Eight focused tests in tests/test_archive_preflight.py passed. The
existing TOC was scanned for all in-range codec-19 chunks in restored parts
14, 15, 16, 60, 61, 62, 75, and 233. A total of 88,296 chunks probed:
88,276 in the seven previous parts passed; all 20 in part 233 failed;
one additional chunk in part 233 was out of range. Per-part counts:
14=9289, 15=38403, 16=5048, 60=2088, 61=2976, 62=28147, 75=2325, 233=20.
These are sampled frame-boundary checks, not full decompression or
byte-integrity acceptance. Actual Betilla assembly review reproduced the
new diagnostic. Local runtime source blob hashes were verified against
the candidate commit. Full historical suite and native Blender testing
not run. The Blender archive locally restored in this session is incomplete.
To complete Betilla/Barbara geometry testing, obtain the matching part
233 from the same game installation as the existing TOC, or obtain the
TOC belonging to the supplied archive and keep the datasets separate.
