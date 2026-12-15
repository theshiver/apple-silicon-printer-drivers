# HBPL v1 encoder (from warpgatelabs/dell-c1660w-universal-mac-driver)

These files are based on
[warpgatelabs/dell-c1660w-universal-mac-driver](https://github.com/warpgatelabs/dell-c1660w-universal-mac-driver),
commit `24be13d9f72194b0ec81f762a788ee167dd8b65b` (release v0.1.0), Copyright 2026 Warpgate LLC,
licensed under the Apache License 2.0 (`LICENSE`, `NOTICE`):

| file | from | what it is |
|---|---|---|
| `hbpl.c`, `hbpl.h` | `src/` | HBPL v1 page compressor and job framing (PJL header, page records) |
| `color.c`, `color.h`, `color_tables.h` | `app/` | RGB/gray to K,C,M,Y toner amounts, measured from Dell's own driver |
| `SPEC.md` | `SPEC.md` | the HBPL v1 job format the encoder implements |

### Local modifications

`hbpl.h` and `hbpl.c` add three helper entry points while keeping `hbpl_encode_page`,
`hbpl_append_page`, and the HBPL v1 wire format unchanged:

- `hbpl_encode_page_inplace` encodes directly from a caller-provided sentinel-padded page buffer
  of `((size_t)stride + 1 + (size_t)stride * height) * bpp` bytes without allocating or copying a
  second full-page work buffer.
- `hbpl_append_page_header` and `hbpl_append_page_trailer` split `hbpl_append_page` around the
  compressed page data block so callers can stream page framing and compressed payloads directly
  without copying compressed page data into a second output buffer.

warpgatelabs ships them as a PAPPL Printer Application (a driverless IPP Everywhere service).
This package needs a classic CUPS filter instead, so `build/rastertohbpl1.c` wraps the same
encoder and color tables, following that application's job logic (crop to the imageable area,
8 blank columns on the left, per-page records). `build/build-hbpl1.sh` compiles them.

To update, copy the same files from a newer warpgatelabs commit and change the commit above.
