"""Regression tests for raster validation, gray screening and the firmware wait in build/rastertofoo.c."""
import os
import socket
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
RASTERTOFOO_C = ROOT / "build/rastertofoo.c"

# Minimal stub CUPS headers so build/rastertofoo.c can be compiled with ASan
# on any platform without system CUPS development headers.
STUB_CUPS_H = """\
#ifndef STUB_CUPS_H
#define STUB_CUPS_H
#endif
"""

STUB_PPD_H = """\
#ifndef STUB_PPD_H
#define STUB_PPD_H

typedef struct {
    char name[41];
    float width;
    float length;
} ppd_size_t;

typedef struct {
    char name[41];
    char spec[41];
    char *value;
} ppd_attr_t;

typedef struct {
    int num_sizes;
    ppd_size_t *sizes;
} ppd_file_t;

ppd_file_t *ppdOpenFile(const char *filename);
ppd_attr_t *ppdFindAttr(ppd_file_t *ppd, const char *name, const char *spec);
void ppdClose(ppd_file_t *ppd);

#endif
"""

STUB_RASTER_H = """\
#ifndef STUB_RASTER_H
#define STUB_RASTER_H

typedef enum {
    CUPS_RASTER_READ = 0
} cups_mode_t;

typedef enum {
    CUPS_ORDER_CHUNKED = 0,
    CUPS_ORDER_BANDED = 1,
    CUPS_ORDER_PLANAR = 2
} cups_order_t;

typedef enum {
    CUPS_CSPACE_W = 0,
    CUPS_CSPACE_RGB = 1,
    CUPS_CSPACE_K = 3,
    CUPS_CSPACE_CMYK = 6,
    CUPS_CSPACE_SW = 18,
    CUPS_CSPACE_SRGB = 19
} cups_cspace_t;

typedef struct {
    unsigned HWResolution[2];
    unsigned PageSize[2];
    float cupsPageSize[2];
    float cupsImagingBBox[4];
    unsigned NumCopies;
    unsigned cupsWidth;
    unsigned cupsHeight;
    unsigned cupsBitsPerColor;
    unsigned cupsBytesPerLine;
    cups_order_t cupsColorOrder;
    cups_cspace_t cupsColorSpace;
} cups_page_header2_t;

typedef struct cups_raster_s cups_raster_t;

cups_raster_t *cupsRasterOpen(int fd, cups_mode_t mode);
unsigned cupsRasterReadHeader2(cups_raster_t *r, cups_page_header2_t *h);
unsigned cupsRasterReadPixels(cups_raster_t *r, unsigned char *p, unsigned len);
void cupsRasterClose(cups_raster_t *r);

#endif
"""

STUB_SIDECHANNEL_H = """\
#ifndef STUB_SIDECHANNEL_H
#define STUB_SIDECHANNEL_H

#define CUPS_SC_FD 4

typedef enum {
    CUPS_SC_CMD_GET_DEVICE_ID = 4
} cups_sc_command_t;

typedef enum {
    CUPS_SC_STATUS_OK = 0,
    CUPS_SC_STATUS_TIMEOUT = 2,
    CUPS_SC_STATUS_NOT_IMPLEMENTED = 4
} cups_sc_status_t;

cups_sc_status_t cupsSideChannelDoRequest(
    cups_sc_command_t command, char *data, int *datalen, double timeout);

#endif
"""

STUB_CUPS_C = """\
#include <cups/cups.h>
#include <cups/ppd.h>
#include <cups/raster.h>
#include <cups/sidechannel.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

struct cups_raster_s {
    int fd;
    int pages_read;
};

static ppd_size_t g_size = { "Letter", 612.0f, 792.0f };
static ppd_file_t g_ppd = { 1, &g_size };
static ppd_attr_t g_color_attr = { "foo2Args", "Letter", "-g1024x16 -p1" };
static ppd_attr_t g_firmware_attr = { "foo2Firmware", "", "test.dl" };
static ppd_attr_t g_gray_attr = { "foo2GrayArgs", "Letter", "-g1024x16 -p1" };

ppd_file_t *ppdOpenFile(const char *filename)
{
    return filename && *filename ? &g_ppd : NULL;
}

ppd_attr_t *ppdFindAttr(ppd_file_t *ppd, const char *name, const char *spec)
{
    (void)ppd;
    (void)spec;
    if (strcmp(name, "foo2Args") == 0)
        return &g_color_attr;
    if (strcmp(name, "foo2GrayArgs") == 0)
        return &g_gray_attr;
    if (strcmp(name, "foo2Firmware") == 0 && getenv("STUB_DEVICE"))
        return &g_firmware_attr;
    return NULL;
}

void ppdClose(ppd_file_t *ppd)
{
    (void)ppd;
}

cups_sc_status_t cupsSideChannelDoRequest(
    cups_sc_command_t command, char *data, int *datalen, double timeout)
{
    /* STUB_DEVICE: one letter per request, the last one repeating: s(ilent), n(o firmware), f(irmware) */
    static int calls = 0;
    const char *device = getenv("STUB_DEVICE");
    (void)command;
    (void)timeout;
    if (device) {
        size_t last = strlen(device) - 1, i = (size_t)calls++;
        char c = device[i < last ? i : last];
        if (c == 's') {
            usleep(20000);
            return CUPS_SC_STATUS_TIMEOUT;
        }
        *datalen = snprintf(data, (size_t)*datalen, "MFG:HP;MDL:X;%s", c == 'f' ? "FWVER:1;" : "");
        return CUPS_SC_STATUS_OK;
    }
    return CUPS_SC_STATUS_NOT_IMPLEMENTED;
}

static int read_full(int fd, void *buf, size_t n)
{
    unsigned char *p = buf;
    while (n > 0) {
        ssize_t r = read(fd, p, n);
        if (r <= 0)
            return 0;
        p += (size_t)r;
        n -= (size_t)r;
    }
    return 1;
}

cups_raster_t *cupsRasterOpen(int fd, cups_mode_t mode)
{
    (void)mode;
    cups_raster_t *r = calloc(1, sizeof(*r));
    if (r)
        r->fd = fd;
    return r;
}

/*
 * Test raster file format (6 x uint32_t little-endian):
 *   cupsWidth, cupsHeight, cupsBitsPerColor, cupsBytesPerLine,
 *   cupsColorOrder, cupsColorSpace
 * followed by raw pixel bytes.
 */
unsigned cupsRasterReadHeader2(cups_raster_t *r, cups_page_header2_t *h)
{
    uint32_t fields[6];
    if (!read_full(r->fd, fields, sizeof(fields)))
        return 0;
    memset(h, 0, sizeof(*h));
    h->HWResolution[0] = 600;
    h->HWResolution[1] = 600;
    h->PageSize[0] = 612;
    h->PageSize[1] = 792;
    h->cupsPageSize[0] = 612.0f;
    h->cupsPageSize[1] = 792.0f;
    h->cupsImagingBBox[0] = 0.0f;
    h->cupsImagingBBox[1] = 0.0f;
    h->cupsImagingBBox[2] = 612.0f;
    h->cupsImagingBBox[3] = 792.0f;
    h->NumCopies = 1;
    h->cupsWidth = fields[0];
    h->cupsHeight = fields[1];
    h->cupsBitsPerColor = fields[2];
    h->cupsBytesPerLine = fields[3];
    h->cupsColorOrder = (cups_order_t)fields[4];
    h->cupsColorSpace = (cups_cspace_t)fields[5];
    r->pages_read++;
    return 1;
}

unsigned cupsRasterReadPixels(cups_raster_t *r, unsigned char *p, unsigned len)
{
    return read_full(r->fd, p, len) ? len : 0;
}

void cupsRasterClose(cups_raster_t *r)
{
    free(r);
}

int foo2_main(int argc, char **argv)
{
    unsigned char buf[4096];
    size_t n;
    (void)argc;
    (void)argv;
    while ((n = fread(buf, 1, sizeof(buf), stdin)) > 0) {
        if (fwrite(buf, 1, n, stdout) != n)
            return 1;
    }
    return 0;
}
"""

CUPS_ORDER_CHUNKED = 0
CUPS_ORDER_BANDED = 1

CUPS_CSPACE_W = 0
CUPS_CSPACE_RGB = 1
CUPS_CSPACE_K = 3
CUPS_CSPACE_CMYK = 6
CUPS_CSPACE_SRGB = 19


def make_raster_case(path: Path, width: int, height: int, bits: int,
                     bpl: int, order: int, cspace: int,
                     pixel_byte: int = 0x55) -> Path:
    header = struct.pack("<6I", width, height, bits, bpl, order, cspace)
    pixels = bytes([pixel_byte]) * (bpl * height)
    path.write_bytes(header + pixels)
    return path


class RastertofooValidationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.tmp = Path(cls._tmpdir.name)
        inc_cups = cls.tmp / "include" / "cups"
        inc_cups.mkdir(parents=True)
        (inc_cups / "cups.h").write_text(STUB_CUPS_H)
        (inc_cups / "ppd.h").write_text(STUB_PPD_H)
        (inc_cups / "raster.h").write_text(STUB_RASTER_H)
        (inc_cups / "sidechannel.h").write_text(STUB_SIDECHANNEL_H)
        stub_c = cls.tmp / "stub_cups.c"
        stub_c.write_text(STUB_CUPS_C)
        cls.ppd = cls.tmp / "dummy.ppd"
        cls.ppd.write_text("*PPD-Adobe: \"4.3\"\n")
        cls.binary = cls.tmp / "rastertofoo_asan"

        cmd = [
            "cc",
            "-fsanitize=address",
            "-g",
            "-O1",
            "-Wall",
            "-Wextra",
            f"-I{cls.tmp / 'include'}",
            str(RASTERTOFOO_C),
            str(stub_c),
            "-o",
            str(cls.binary),
            "-lm",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(
                f"Failed to compile rastertofoo_asan:\n{res.stderr}"
            )

    @classmethod
    def tearDownClass(cls):
        cls._tmpdir.cleanup()

    def run_filter(self, raster_path: Path):
        env = os.environ.copy()
        env["PPD"] = str(self.ppd)
        env["ASAN_OPTIONS"] = "detect_leaks=0:halt_on_error=1"
        return subprocess.run(
            [str(self.binary), "1", "user", "title", "1", "", str(raster_path)],
            capture_output=True,
            env=env,
        )

    def assert_rejected_cleanly(self, name: str, width: int, height: int,
                                bits: int, bpl: int, order: int, cspace: int):
        ras = make_raster_case(
            self.tmp / f"{name}.ras", width, height, bits, bpl, order, cspace
        )
        res = self.run_filter(ras)
        stderr = res.stderr.decode("utf-8", errors="replace")
        self.assertEqual(
            res.returncode,
            1,
            f"{name}: expected exit code 1, got {res.returncode}\nstderr:\n{stderr}",
        )
        self.assertIn(
            "ERROR: rastertofoo:",
            stderr,
            f"{name}: missing ERROR: rastertofoo: in stderr:\n{stderr}",
        )
        self.assertNotIn(
            "AddressSanitizer",
            stderr,
            f"{name}: unexpected AddressSanitizer error:\n{stderr}",
        )

    def assert_accepted(self, name: str, width: int, height: int,
                        bits: int, bpl: int, order: int, cspace: int):
        ras = make_raster_case(
            self.tmp / f"{name}.ras", width, height, bits, bpl, order, cspace
        )
        res = self.run_filter(ras)
        stderr = res.stderr.decode("utf-8", errors="replace")
        self.assertEqual(
            res.returncode,
            0,
            f"{name}: expected exit code 0, got {res.returncode}\nstderr:\n{stderr}",
        )
        self.assertNotIn("AddressSanitizer", stderr)
        self.assertTrue(
            res.stdout.startswith(b"P4\n"),
            f"{name}: expected P4 plane output",
        )

    def test_undersized_mono_rejected(self):
        self.assert_rejected_cleanly(
            "mono_bpl0", 1024, 1, 1, 0, CUPS_ORDER_CHUNKED, CUPS_CSPACE_K
        )
        self.assert_rejected_cleanly(
            "mono_bpl1", 1024, 1, 1, 1, CUPS_ORDER_CHUNKED, CUPS_CSPACE_K
        )
        self.assert_rejected_cleanly(
            "mono_bpl127", 1024, 1, 1, 127, CUPS_ORDER_CHUNKED, CUPS_CSPACE_K
        )
        # Non-byte-aligned width: 13 pixels requires 2 bytes per line.
        self.assert_rejected_cleanly(
            "mono_unaligned_short", 13, 1, 1, 1, CUPS_ORDER_CHUNKED, CUPS_CSPACE_K
        )

    def test_undersized_cmyk_rejected(self):
        self.assert_rejected_cleanly(
            "cmyk_bpl0", 1024, 1, 1, 0, CUPS_ORDER_BANDED, CUPS_CSPACE_CMYK
        )
        self.assert_rejected_cleanly(
            "cmyk_bpl1", 1024, 1, 1, 1, CUPS_ORDER_BANDED, CUPS_CSPACE_CMYK
        )
        self.assert_rejected_cleanly(
            "cmyk_bpl128", 1024, 1, 1, 128, CUPS_ORDER_BANDED, CUPS_CSPACE_CMYK
        )
        self.assert_rejected_cleanly(
            "cmyk_bpl511", 1024, 1, 1, 511, CUPS_ORDER_BANDED, CUPS_CSPACE_CMYK
        )
        # Not divisible by 4 bands.
        self.assert_rejected_cleanly(
            "cmyk_bpl513", 1024, 1, 1, 513, CUPS_ORDER_BANDED, CUPS_CSPACE_CMYK
        )

    def test_undersized_rgb_rejected(self):
        self.assert_rejected_cleanly(
            "srgb_bpl0", 1024, 1, 8, 0, CUPS_ORDER_CHUNKED, CUPS_CSPACE_SRGB
        )
        self.assert_rejected_cleanly(
            "srgb_bpl1", 1024, 1, 8, 1, CUPS_ORDER_CHUNKED, CUPS_CSPACE_SRGB
        )
        self.assert_rejected_cleanly(
            "srgb_bpl3071", 1024, 1, 8, 3071, CUPS_ORDER_CHUNKED, CUPS_CSPACE_SRGB
        )
        self.assert_rejected_cleanly(
            "rgb_bpl1", 1024, 1, 8, 1, CUPS_ORDER_CHUNKED, CUPS_CSPACE_RGB
        )

    def test_width_overflow_rejected(self):
        # 0xFFFFFFF9 + 7 would wrap 32-bit unsigned to 0.
        self.assert_rejected_cleanly(
            "mono_width_overflow",
            0xFFFFFFF9,
            1,
            1,
            1,
            CUPS_ORDER_CHUNKED,
            CUPS_CSPACE_K,
        )
        # 0x55555556 * 3 would wrap 32-bit unsigned to 2.
        self.assert_rejected_cleanly(
            "rgb_width_overflow",
            0x55555556,
            1,
            8,
            10,
            CUPS_ORDER_CHUNKED,
            CUPS_CSPACE_SRGB,
        )

    def test_valid_rasters_accepted(self):
        self.assert_accepted(
            "mono_valid", 1024, 2, 1, 128, CUPS_ORDER_CHUNKED, CUPS_CSPACE_K
        )
        self.assert_accepted(
            "mono_unaligned_valid", 13, 1, 1, 2, CUPS_ORDER_CHUNKED, CUPS_CSPACE_K
        )
        self.assert_accepted(
            "cmyk_valid", 1024, 1, 1, 512, CUPS_ORDER_BANDED, CUPS_CSPACE_CMYK
        )
        self.assert_accepted(
            "srgb_valid", 1024, 1, 8, 3072, CUPS_ORDER_CHUNKED, CUPS_CSPACE_SRGB
        )

    def test_undersized_gray8_rejected(self):
        self.assert_rejected_cleanly(
            "gray8_bpl128", 1024, 1, 8, 128, CUPS_ORDER_CHUNKED, CUPS_CSPACE_K
        )

    def test_gray8_screen_coverage(self):
        """White stays clean, black stays solid, and grays print about as dark as asked."""
        for level in (0, 1, 64, 128, 192, 254, 255):
            with self.subTest(level=level):
                ras = make_raster_case(
                    self.tmp / f"gray8_{level}.ras", 1024, 16, 8, 1024,
                    CUPS_ORDER_CHUNKED, CUPS_CSPACE_K, level,
                )
                res = self.run_filter(ras)
                self.assertEqual(res.returncode, 0, res.stderr)
                plane = res.stdout[len(b"P4\n1024 16\n"):]
                self.assertEqual(len(plane), 1024 * 16 // 8)
                ink = sum(bin(b).count("1") for b in plane) / (1024 * 16)
                if level in (0, 255):
                    self.assertEqual(ink, level / 255)
                else:
                    self.assertAlmostEqual(ink, level / 255, delta=0.03)

    def run_with_device(self, device: str, timeout: float = 20):
        """Run a job on a printer that needs firmware, with a side channel on fd 4."""
        ras = make_raster_case(
            self.tmp / "firmware.ras", 1024, 1, 1, 128, CUPS_ORDER_CHUNKED, CUPS_CSPACE_K
        )
        ours, theirs = socket.socketpair()

        def side_channel():
            os.dup2(theirs.fileno(), 4)
            os.set_inheritable(4, True)

        env = {**os.environ, "PPD": str(self.ppd), "ASAN_OPTIONS": "detect_leaks=0",
               "STUB_DEVICE": device, "FOO2_LOADER_WAIT": "2"}
        with ours, theirs:
            return subprocess.run(
                [str(self.binary), "1", "user", "title", "1", "", str(ras)],
                capture_output=True, env=env, close_fds=False,
                preexec_fn=side_channel, timeout=timeout,
            )

    def test_page_waits_for_firmware(self):
        for device in ("f", "nf", "sssf", "ssnf"):
            with self.subTest(device=device):
                res = self.run_with_device(device)
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertTrue(res.stdout.startswith(b"P4\n"))

    def test_nothing_sent_without_firmware(self):
        res = self.run_with_device("n")
        self.assertEqual(res.returncode, 1)
        self.assertEqual(res.stdout, b"")
        self.assertIn(b"ERROR: The printer's firmware isn't running", res.stderr)

    def test_nothing_sent_while_printer_is_off(self):
        with self.assertRaises(subprocess.TimeoutExpired) as caught:
            self.run_with_device("s", timeout=3)
        self.assertFalse(caught.exception.stdout)


if __name__ == "__main__":
    unittest.main()
