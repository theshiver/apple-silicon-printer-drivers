"""AddressSanitizer regression and bounds tests for build/rastertohbpl1.c."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"

# Raw raster generator: writes CUPS_RASTER_SYNC + cups_page_header2_t + pixel rows.
GEN_RASTER_C = r"""
#include <cups/raster.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static float parse_float(const char *s) {
    if (!strcmp(s, "nan")) return NAN;
    if (!strcmp(s, "inf")) return INFINITY;
    if (!strcmp(s, "-inf")) return -INFINITY;
    return strtof(s, NULL);
}

int main(int argc, char **argv) {
    if (argc != 15) {
        fprintf(stderr, "bad args: %d\n", argc);
        return 2;
    }
    const char *out_path = argv[1];
    FILE *f = fopen(out_path, "wb");
    if (!f) {
        perror("fopen");
        return 2;
    }
    uint32_t sync = CUPS_RASTER_SYNC;
    if (fwrite(&sync, sizeof sync, 1, f) != 1) {
        fprintf(stderr, "fwrite sync failed\n");
        fclose(f);
        return 2;
    }

    cups_page_header2_t h;
    memset(&h, 0, sizeof h);
    h.HWResolution[0] = (unsigned)strtoul(argv[2], NULL, 0);
    h.HWResolution[1] = (unsigned)strtoul(argv[3], NULL, 0);
    h.cupsBitsPerColor = (unsigned)strtoul(argv[4], NULL, 0);
    h.cupsBitsPerPixel = (unsigned)strtoul(argv[5], NULL, 0);
    h.cupsColorOrder = CUPS_ORDER_CHUNKED;
    h.cupsColorSpace = (cups_cspace_t)strtol(argv[6], NULL, 0);
    h.cupsPageSize[0] = parse_float(argv[7]);
    h.cupsPageSize[1] = parse_float(argv[8]);
    h.cupsImagingBBox[0] = parse_float(argv[9]);
    h.cupsImagingBBox[3] = parse_float(argv[10]);
    h.cupsWidth = (unsigned)strtoul(argv[11], NULL, 0);
    h.cupsHeight = (unsigned)strtoul(argv[12], NULL, 0);
    h.cupsBytesPerLine = (unsigned)strtoul(argv[13], NULL, 0);
    unsigned write_rows = (unsigned)strtoul(argv[14], NULL, 0);

    if (fwrite(&h, sizeof h, 1, f) != 1) {
        fprintf(stderr, "fwrite header failed\n");
        fclose(f);
        return 2;
    }

    if (write_rows > 0 && h.cupsBytesPerLine > 0) {
        unsigned char *row = calloc(1, h.cupsBytesPerLine);
        if (!row) {
            fclose(f);
            return 2;
        }
        /* Non-white pixels so color conversion and compression do real work. */
        memset(row, 0x80, h.cupsBytesPerLine);
        for (unsigned y = 0; y < write_rows; y++) {
            if (fwrite(row, 1, h.cupsBytesPerLine, f) != h.cupsBytesPerLine) {
                fprintf(stderr, "fwrite pixels failed\n");
                free(row);
                fclose(f);
                return 2;
            }
        }
        free(row);
    }

    fclose(f);
    return 0;
}
"""

# Minimal CUPS raster reader stub that delivers raw headers directly to rastertohbpl1.c
# without libcups-version-dependent pre-filtering, so rastertohbpl1's own bounds checks
# are always exercised under AddressSanitizer.
RAW_RASTER_STUB_C = r"""
#include <cups/raster.h>
#include <stdint.h>
#include <stdlib.h>
#include <unistd.h>

struct _cups_raster_s {
    int fd;
};

static ssize_t read_full(int fd, void *buf, size_t n) {
    unsigned char *p = (unsigned char *)buf;
    size_t got = 0;
    while (got < n) {
        ssize_t r = read(fd, p + got, n - got);
        if (r <= 0)
            return (ssize_t)got;
        got += (size_t)r;
    }
    return (ssize_t)got;
}

cups_raster_t *cupsRasterOpen(int fd, cups_mode_t mode) {
    (void)mode;
    uint32_t sync = 0;
    if (read_full(fd, &sync, sizeof sync) != (ssize_t)sizeof sync)
        return NULL;
    cups_raster_t *r = calloc(1, sizeof *r);
    if (r)
        r->fd = fd;
    return r;
}

unsigned cupsRasterReadHeader2(cups_raster_t *r, cups_page_header2_t *h) {
    if (!r || !h)
        return 0;
    return read_full(r->fd, h, sizeof *h) == (ssize_t)sizeof *h ? 1u : 0u;
}

unsigned cupsRasterReadPixels(cups_raster_t *r, unsigned char *p, unsigned len) {
    if (!r || !p)
        return 0;
    ssize_t got = read_full(r->fd, p, len);
    return got > 0 ? (unsigned)got : 0u;
}

void cupsRasterClose(cups_raster_t *r) {
    free(r);
}
"""

CUPS_CSPACE_SW = 18
CUPS_CSPACE_SRGB = 19


class RasterToHbpl1BoundsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._tmp.name)
        cls.filter_bin = cls.tmp / "rastertohbpl1_asan"
        cls.stub_filter_bin = cls.tmp / "rastertohbpl1_stub_asan"
        cls.gen_bin = cls.tmp / "gen_raster"
        gen_c = cls.tmp / "gen_raster.c"
        stub_c = cls.tmp / "raw_raster_stub.c"
        gen_c.write_text(GEN_RASTER_C)
        stub_c.write_text(RAW_RASTER_STUB_C)

        libs = ["-lcups"] if sys.platform == "darwin" else ["-lcupsimage", "-lcups", "-lm"]
        stub_libs = ["-lcups"] if sys.platform == "darwin" else ["-lcups", "-lm"]
        asan_flags = [
            "-fsanitize=address",
            "-fno-omit-frame-pointer",
            "-g",
            "-O1",
            "-Wall",
            "-Wno-deprecated-declarations",
        ]
        # Build against real libcups for end-to-end valid job verification.
        subprocess.run(
            [
                "cc",
                *asan_flags,
                "-o",
                str(cls.filter_bin),
                str(BUILD / "rastertohbpl1.c"),
                str(BUILD / "hbpl1/hbpl.c"),
                str(BUILD / "hbpl1/color.c"),
                *libs,
            ],
            check=True,
        )
        # Build against raw raster reader stub so malformed headers always reach rastertohbpl1.c.
        subprocess.run(
            [
                "cc",
                *asan_flags,
                "-o",
                str(cls.stub_filter_bin),
                str(BUILD / "rastertohbpl1.c"),
                str(BUILD / "hbpl1/hbpl.c"),
                str(BUILD / "hbpl1/color.c"),
                str(stub_c),
                *stub_libs,
            ],
            check=True,
        )
        subprocess.run(
            [
                "cc",
                "-O1",
                "-Wall",
                "-Wno-deprecated-declarations",
                "-o",
                str(cls.gen_bin),
                str(gen_c),
                *stub_libs,
            ],
            check=True,
        )

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def run_raster(
        self,
        *,
        use_stub=True,
        res_x=600,
        res_y=600,
        bpc=8,
        bpp=24,
        cspace=CUPS_CSPACE_SRGB,
        pw="612.0",
        ph="792.0",
        bbox_x0="11.62",
        bbox_y1="780.38",
        width=16,
        height=16,
        bpl=48,
        write_rows=16,
        options="",
    ):
        ras_path = self.tmp / f"{self._testMethodName}.ras"
        subprocess.run(
            [
                str(self.gen_bin),
                str(ras_path),
                str(res_x),
                str(res_y),
                str(bpc),
                str(bpp),
                str(cspace),
                str(pw),
                str(ph),
                str(bbox_x0),
                str(bbox_y1),
                str(width),
                str(height),
                str(bpl),
                str(write_rows),
            ],
            check=True,
        )
        env = dict(os.environ)
        env["ASAN_OPTIONS"] = "detect_leaks=0:abort_on_error=0:halt_on_error=1"
        env.pop("PPD", None)
        binary = self.stub_filter_bin if use_stub else self.filter_bin
        return subprocess.run(
            [str(binary), "1", "user", "test", "1", options, str(ras_path)],
            capture_output=True,
            env=env,
        )

    def assertRejectedCleanly(self, proc):
        stderr = proc.stderr.decode("utf-8", errors="replace")
        self.assertNotIn("AddressSanitizer", stderr, f"ASan error:\n{stderr}")
        self.assertNotIn("No pages found in the raster data", stderr, f"Header did not reach filter:\n{stderr}")
        self.assertNotEqual(proc.returncode, 0, f"expected non-zero exit, stderr:\n{stderr}")
        self.assertIn("ERROR:", stderr, f"expected ERROR: message, stderr:\n{stderr}")

    def test_rejects_32bit_rgb_width_wraparound(self):
        # 0x55555556u * 3u wraps to 2u in 32-bit unsigned arithmetic.
        proc = self.run_raster(
            width=0x55555556,
            height=16,
            bpl=16,
            write_rows=16,
        )
        self.assertRejectedCleanly(proc)

    def test_rejects_oversized_width_above_int_max(self):
        proc = self.run_raster(
            width=0x80000000,
            height=16,
            bpl=48,
            write_rows=0,
        )
        self.assertRejectedCleanly(proc)

    def test_rejects_oversized_height_above_limit(self):
        proc = self.run_raster(
            width=64,
            height=100000,
            bpl=192,
            write_rows=0,
        )
        self.assertRejectedCleanly(proc)

    def test_rejects_excessive_bytes_per_line(self):
        proc = self.run_raster(
            width=64,
            height=16,
            bpl=0x10000000,
            write_rows=0,
        )
        self.assertRejectedCleanly(proc)

    def test_rejects_nan_and_inf_page_size(self):
        for pw, ph in [("nan", "792.0"), ("612.0", "inf"), ("-inf", "792.0")]:
            with self.subTest(pw=pw, ph=ph):
                proc = self.run_raster(pw=pw, ph=ph, write_rows=0)
                self.assertRejectedCleanly(proc)

    def test_rejects_nan_and_inf_imaging_bbox(self):
        for x0, y1 in [("nan", "780.38"), ("11.62", "inf"), ("-inf", "780.38")]:
            with self.subTest(x0=x0, y1=y1):
                proc = self.run_raster(bbox_x0=x0, bbox_y1=y1, write_rows=0)
                self.assertRejectedCleanly(proc)

    def test_rejects_oversized_page_dimensions(self):
        proc = self.run_raster(pw="1e9", ph="792.0", write_rows=0)
        self.assertRejectedCleanly(proc)

    def test_rejects_huge_finite_imaging_bbox(self):
        proc = self.run_raster(bbox_x0="1e9", bbox_y1="780.38", write_rows=0)
        self.assertRejectedCleanly(proc)

    def test_rejects_too_small_page(self):
        proc = self.run_raster(pw="10.0", ph="10.0", write_rows=0)
        self.assertRejectedCleanly(proc)
        self.assertIn("too small to print", proc.stderr.decode("utf-8", errors="replace"))

    def test_valid_rgb_letter_job(self):
        # End-to-end with real libcups: small cropped raster on Letter sheet (dx > 0).
        proc = self.run_raster(
            use_stub=False,
            pw="612.0",
            ph="792.0",
            bbox_x0="20.0",
            bbox_y1="772.0",
            width=64,
            height=32,
            bpl=64 * 3,
            write_rows=32,
        )
        stderr = proc.stderr.decode("utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, f"unexpected failure:\n{stderr}")
        self.assertNotIn("AddressSanitizer", stderr)
        self.assertIn("PAGE: 1 1", stderr)
        self.assertIn(b"@PJL ENTER LANGUAGE=HBPL", proc.stdout)
        self.assertIn(b"@PJL SET RENDERMODE=COLOR", proc.stdout)
        self.assertIn(b"@PJL EOJ", proc.stdout[-32:])

    def test_valid_gray_custom_page_job(self):
        # End-to-end with real libcups: custom paper size in grayscale mode.
        proc = self.run_raster(
            use_stub=False,
            bpp=8,
            cspace=CUPS_CSPACE_SW,
            pw="100.0",
            ph="120.0",
            bbox_x0="11.0",
            bbox_y1="109.0",
            width=128,
            height=64,
            bpl=128,
            write_rows=64,
        )
        stderr = proc.stderr.decode("utf-8", errors="replace")
        self.assertEqual(proc.returncode, 0, f"unexpected failure:\n{stderr}")
        self.assertNotIn("AddressSanitizer", stderr)
        self.assertIn("PAGE: 1 1", stderr)
        self.assertIn(b"@PJL ENTER LANGUAGE=HBPL", proc.stdout)
        self.assertIn(b"@PJL SET RENDERMODE=GRAYSCALE", proc.stdout)
        self.assertIn(b"@PJL EOJ", proc.stdout[-32:])


if __name__ == "__main__":
    unittest.main()
