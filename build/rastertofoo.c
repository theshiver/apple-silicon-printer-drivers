/*
 * CUPS raster -> foo2zjs family stream, replacing Ghostscript + foo2*-wrapper on macOS.
 *
 *   cgpdftoraster -> rastertofoo2<family> -> printer
 *
 * Built once per family and linked with that family's unmodified foo2*.c, whose main() is
 * renamed foo2_main (build/build-foo2.sh). It runs in a forked child rather than an exec'd
 * tool, so nothing depends on what the cupsd sandbox lets a filter launch.
 *
 * The PPD (build/gen-foo2-ppds.py) carries the exact arguments upstream's wrapper passes for
 * each paper size: *foo2Args <PageSize> for color, *foo2GrayArgs <PageSize> for mono.
 *
 * License: GPL-2.0-or-later, same as foo2zjs.
 */
#include <cups/cups.h>
#include <cups/ppd.h>
#include <cups/raster.h>
#include <cups/sidechannel.h>
#include <errno.h>
#include <fcntl.h>
#include <math.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define LOADER_WAIT 45 /* seconds the hotplug loader gets to have the firmware running */
#define MAX_ARGS 64

int foo2_main(int argc, char **argv);

#define NO_ANSWER (-2)

/*
 * 1 = firmware running, 0 = not yet, NO_ANSWER = the backend is there but silent, which is what
 * it is until it has opened the printer, -1 = can't tell (no backend, or one that can't ask).
 */
static int firmware_running(void)
{
    char id[2048];
    int len = sizeof(id) - 1;
    struct pollfd p = {CUPS_SC_FD, POLLIN, 0};
    cups_sc_status_t status;

    if (poll(&p, 1, 0) < 0 || (p.revents & (POLLNVAL | POLLHUP | POLLERR)))
        return -1;
    status = cupsSideChannelDoRequest(CUPS_SC_CMD_GET_DEVICE_ID, id, &len, 5.0);
    if (status == CUPS_SC_STATUS_TIMEOUT)
        return NO_ANSWER;
    if (status != CUPS_SC_STATUS_OK || len <= 0)
        return -1;
    id[len] = 0;
    return strstr(id, "FWVER:") != NULL;
}

/*
 * These printers lose their firmware at power off, and foo2-firmware-loader sends it when they
 * come back. A page sent to a printer without firmware hangs it until it is switched off, so wait
 * for the firmware and fail the job if it never starts. The job can't send it itself: on a real
 * LaserJet 1020, firmware sent in the job's own USB session leaves the printer hung as well.
 */
static void wait_for_firmware(void)
{
    const char *wait = getenv("FOO2_LOADER_WAIT"); /* for tests; cupsd gives filters a clean environment */
    int state = firmware_running();
    time_t end;

    if (state == NO_ANSWER) {
        fprintf(stderr, "INFO: Waiting for the printer\n");
        while (state == NO_ANSWER)
            state = firmware_running(); /* takes 5 s; cupsd ends us if the job is canceled */
    }
    if (state == 0) {
        fprintf(stderr, "INFO: Waiting for the printer's firmware\n");
        end = time(NULL) + (wait ? atoi(wait) : LOADER_WAIT);
        while ((state == 0 || state == NO_ANSWER) && time(NULL) < end) {
            sleep(1);
            state = firmware_running();
        }
    }
    if (state == 0 || state == NO_ANSWER) {
        fprintf(stderr, "ERROR: The printer's firmware isn't running. Turn the printer off and on, then print again.\n");
        exit(1);
    }
    fprintf(stderr, "DEBUG: rastertofoo: firmware state %d\n", state);
}

/* The PPD size this raster page was rendered for; cupsPageSizeName is often empty. */
static const char *page_name(ppd_file_t *ppd, const cups_page_header2_t *h)
{
    for (int i = 0; i < ppd->num_sizes; i++) {
        ppd_size_t *s = ppd->sizes + i;
        if (abs((int)(s->width - h->PageSize[0])) <= 2 && abs((int)(s->length - h->PageSize[1])) <= 2)
            return s->name;
    }
    return NULL;
}

static pid_t start_foo2(char *args, int *fd)
{
    char *argv[MAX_ARGS + 2], *tok;
    int argc = 0, p[2];
    pid_t pid;

    argv[argc++] = "foo2";
    for (tok = strtok(args, " "); tok && argc <= MAX_ARGS; tok = strtok(NULL, " "))
        argv[argc++] = tok;
    argv[argc] = NULL;
    if (pipe(p) || (pid = fork()) < 0) {
        fprintf(stderr, "ERROR: rastertofoo: can't start encoder: %s\n", strerror(errno));
        exit(1);
    }
    if (pid == 0) {
        dup2(p[0], 0);
        close(p[0]);
        close(p[1]);
        exit(foo2_main(argc, argv));
    }
    close(p[0]);
    *fd = p[1];
    return pid;
}

/* Value of "-g <W>x<H>" (the page in pixels), which foo2* expects the image to match. */
static void page_pixels(const char *args, unsigned *w, unsigned *h)
{
    const char *g = strstr(args, "-g");
    if (!g || sscanf(g + 2, "%ux%u", w, h) != 2) {
        fprintf(stderr, "ERROR: rastertofoo: no page size in %s\n", args);
        exit(1);
    }
}

static void write_plane(FILE *out, const unsigned char *plane, unsigned w, unsigned h)
{
    fprintf(out, "P4\n%u %u\n", w, h);
    if (fwrite(plane, (w + 7) / 8, h, out) != h) {
        fprintf(stderr, "ERROR: rastertofoo: encoder stopped: %s\n", strerror(errno));
        exit(1);
    }
}

/* OR nbits of src into dst starting at bit x, keeping inside bpl bytes of dst and src_len bytes of src. */
static void put_bits(unsigned char *dst, size_t bpl, unsigned x, const unsigned char *src, size_t src_len, unsigned nbits, int invert)
{
    size_t nbytes = ((size_t)nbits / 8) + ((nbits & 7) != 0);
    if (src_len < nbytes)
        nbytes = src_len;
    for (size_t i = 0; i < nbytes; i++) {
        unsigned char v = invert ? (unsigned char)~src[i] : src[i];
        size_t bit = (size_t)x + i * 8;
        size_t b = bit / 8;
        unsigned s = (unsigned)(bit & 7);

        /* bits past the raster's own width are padding, not ink */
        if ((size_t)nbits - i * 8 < 8)
            v &= (unsigned char)(0xff << (8 - ((size_t)nbits - i * 8)));
        if (b < bpl)
            dst[b] |= (unsigned char)(v >> s);
        if (s && b + 1 < bpl)
            dst[b + 1] |= (unsigned char)(v << (8 - s));
    }
}

/*
 * Copy one raster page into P4 planes of exactly w x rows. cgpdftoraster renders only the
 * PPD's imageable area, so the raster goes back where that area sits on the page; anything
 * past the page is cropped and the rest stays white.
 * Mono is one plane (K, or W where 1 is white); color is banded CMYK, four planes.
 */
static int read_page(cups_raster_t *r, const cups_page_header2_t *h, unsigned char **planes, int n, unsigned w, unsigned rows)
{
    size_t bpl = ((size_t)w / 8) + ((w & 7) != 0), band = h->cupsBytesPerLine / (unsigned)n;
    unsigned char *line = malloc(h->cupsBytesPerLine);
    int invert = h->cupsColorSpace == CUPS_CSPACE_W || h->cupsColorSpace == CUPS_CSPACE_SW;
    unsigned x0 = (unsigned)(h->cupsImagingBBox[0] * h->HWResolution[0] / 72 + 0.5);
    unsigned y0 = (unsigned)((h->cupsPageSize[1] - h->cupsImagingBBox[3]) * h->HWResolution[1] / 72 + 0.5);

    if (!line)
        return -1;
    for (int p = 0; p < n; p++)
        memset(planes[p], 0, bpl * rows);
    for (unsigned y = 0; y < h->cupsHeight; y++) {
        if (cupsRasterReadPixels(r, line, h->cupsBytesPerLine) != h->cupsBytesPerLine) {
            free(line);
            return -1;
        }
        if (y + y0 >= rows)
            continue;
        for (int p = 0; p < n; p++) {
            unsigned char *dst = planes[p] + (y + y0) * bpl;
            put_bits(dst, bpl, x0, line + p * band, band, h->cupsWidth, invert);
            if (w & 7)
                dst[bpl - 1] &= 0xff << (8 - (w & 7));
        }
    }
    free(line);
    return 0;
}

/*
 * 45 degree clustered-dot screen, 106 lpi, 64 levels. cgpdftoraster's own 1-bit output is a fine
 * dispersed dither that JBIG can't compress: a full-page gradient comes to more than the 2 MB of
 * memory in these printers, and they stop partway down the page. Clustered dots compress well.
 */
#define SCREEN_H 8 /* rows at 600 dpi; the tile is as wide on paper as it is high */

static void make_screen(unsigned char *t, unsigned tw)
{
    unsigned n = tw * SCREEN_H, cells = n / 2;
    double spot[64 * SCREEN_H];

    for (unsigned i = 0; i < n; i++) {
        double x = ((i % tw) + 0.5) / tw, y = ((i / tw) + 0.5) / SCREEN_H;
        /* the tiny tilt makes the growth order of symmetric pixels definite */
        spot[i] = cos(2 * M_PI * (x + y)) + cos(2 * M_PI * (x - y)) + 1e-6 * i / n;
    }
    for (unsigned i = 0; i < n; i++) {
        unsigned rank = 0;
        for (unsigned j = 0; j < n; j++)
            rank += spot[j] > spot[i];
        /* two dots per tile, so ranks come in pairs; 1..255, so 0 never prints and 255 always does */
        t[i] = (unsigned char)(1 + (rank / 2) * 254 / (cells - 1));
    }
}

/* 8-bit gray to one screened plane, placed on the page as read_page() does. */
static int read_gray_page(cups_raster_t *r, const cups_page_header2_t *h, unsigned char *plane, unsigned w, unsigned rows)
{
    size_t bpl = ((size_t)w + 7) / 8;
    unsigned char *line = malloc(h->cupsBytesPerLine), screen[64 * SCREEN_H];
    int invert = h->cupsColorSpace == CUPS_CSPACE_W || h->cupsColorSpace == CUPS_CSPACE_SW;
    unsigned x0 = (unsigned)(h->cupsImagingBBox[0] * h->HWResolution[0] / 72 + 0.5);
    unsigned y0 = (unsigned)((h->cupsPageSize[1] - h->cupsImagingBBox[3]) * h->HWResolution[1] / 72 + 0.5);
    unsigned tw = SCREEN_H * h->HWResolution[0] / h->HWResolution[1];

    if (!line)
        return -1;
    if (tw < SCREEN_H || tw > 64)
        tw = SCREEN_H;
    make_screen(screen, tw);
    memset(plane, 0, bpl * rows);
    for (unsigned y = 0; y < h->cupsHeight; y++) {
        if (cupsRasterReadPixels(r, line, h->cupsBytesPerLine) != h->cupsBytesPerLine) {
            free(line);
            return -1;
        }
        if (y + y0 >= rows)
            continue;
        unsigned char *dst = plane + (size_t)(y + y0) * bpl;
        const unsigned char *t = screen + (y % SCREEN_H) * tw;
        for (unsigned x = 0; x < h->cupsWidth && x + x0 < w; x++) {
            unsigned char v = invert ? (unsigned char)~line[x] : line[x];
            if (v >= t[x % tw])
                dst[(x + x0) >> 3] |= (unsigned char)(0x80 >> ((x + x0) & 7));
        }
    }
    free(line);
    return 0;
}

static int read_rgb_page(cups_raster_t *r, const cups_page_header2_t *h, unsigned char **planes, unsigned w, unsigned rows)
{
    size_t bpl = (w + 7) / 8;
    unsigned char *line = malloc(h->cupsBytesPerLine);
    unsigned x0 = (unsigned)(h->cupsImagingBBox[0] * h->HWResolution[0] / 72 + 0.5);
    unsigned y0 = (unsigned)((h->cupsPageSize[1] - h->cupsImagingBBox[3]) * h->HWResolution[1] / 72 + 0.5);
    unsigned cw = h->cupsWidth;
    int16_t *err_cur = calloc((size_t)cw * 4, sizeof(int16_t));
    int16_t *err_nxt = calloc((size_t)cw * 4, sizeof(int16_t));

    if (!line || !err_cur || !err_nxt) {
        free(line);
        free(err_cur);
        free(err_nxt);
        return -1;
    }
    for (int p = 0; p < 4; p++)
        memset(planes[p], 0, bpl * rows);
    for (unsigned y = 0; y < h->cupsHeight; y++) {
        if (cupsRasterReadPixels(r, line, h->cupsBytesPerLine) != h->cupsBytesPerLine) {
            free(line);
            free(err_cur);
            free(err_nxt);
            return -1;
        }
        if (y + y0 >= rows)
            continue;
        size_t row_off = (size_t)(y + y0) * bpl;
        int rev = (int)(y & 1);
        int dir = rev ? -1 : 1;
        unsigned x = rev ? cw - 1 : 0;

        memset(err_nxt, 0, (size_t)cw * 4 * sizeof(int16_t));
        for (unsigned i = 0; i < cw; i++, x += (unsigned)dir) {
            unsigned px = x + x0;
            if (px >= w)
                continue;
            const unsigned char *rgb = line + (size_t)x * 3;
            int c = 255 - rgb[0], m = 255 - rgb[1], yy = 255 - rgb[2];
            int k = c < m ? (c < yy ? c : yy) : (m < yy ? m : yy);
            int ch[4] = { c - k, m - k, yy - k, k };
            size_t byte_idx = row_off + (px >> 3);
            unsigned char mask = (unsigned char)(0x80 >> (px & 7));

            for (int p = 0; p < 4; p++) {
                int raw = ch[p];
                if (raw == 0)
                    continue;
                if (raw == 255) {
                    planes[p][byte_idx] |= mask;
                    continue;
                }
                int val = raw + err_cur[(size_t)x * 4 + p];
                int bit = val >= 128;
                if (bit)
                    planes[p][byte_idx] |= mask;
                int e = val - (bit ? 255 : 0);
                int nx = (int)x + dir;
                int bx = (int)x - dir;
                if (nx >= 0 && (unsigned)nx < cw) {
                    err_cur[(size_t)nx * 4 + p] += (int16_t)((e * 7) / 16);
                    err_nxt[(size_t)nx * 4 + p] += (int16_t)(e / 16);
                }
                err_nxt[(size_t)x * 4 + p] += (int16_t)((e * 5) / 16);
                if (bx >= 0 && (unsigned)bx < cw)
                    err_nxt[(size_t)bx * 4 + p] += (int16_t)((e * 3) / 16);
            }
        }
        int16_t *tmp = err_cur;
        err_cur = err_nxt;
        err_nxt = tmp;
    }
    free(line);
    free(err_cur);
    free(err_nxt);
    return 0;
}

int main(int argc, char **argv)
{
    cups_raster_t *raster;
    cups_page_header2_t h;
    ppd_file_t *ppd;
    ppd_attr_t *attr;
    unsigned char *planes[4] = {0};
    unsigned w = 0, rows = 0;
    int fd = 0, status = 0, pages = 0, input = 0;
    pid_t child = 0;
    FILE *out = NULL;

    if (argc < 6 || argc > 7) {
        fprintf(stderr, "Usage: %s job user title copies options [file]\n", argv[0]);
        return 1;
    }
    setbuf(stderr, NULL);
    signal(SIGPIPE, SIG_IGN);
    if (argc == 7 && (input = open(argv[6], O_RDONLY)) < 0) {
        perror("ERROR: rastertofoo: can't open input");
        return 1;
    }
    if (!(ppd = ppdOpenFile(getenv("PPD")))) {
        fprintf(stderr, "ERROR: rastertofoo: can't open the PPD\n");
        return 1;
    }
    raster = cupsRasterOpen(input, CUPS_RASTER_READ);

    while (cupsRasterReadHeader2(raster, &h)) {
        int rgb = h.cupsColorSpace == CUPS_CSPACE_RGB || h.cupsColorSpace == CUPS_CSPACE_SRGB;
        int color = rgb || h.cupsColorSpace == CUPS_CSPACE_CMYK;
        int gray8 = !color && h.cupsBitsPerColor == 8;
        int n = color ? 4 : 1;

        if (!h.cupsWidth || !h.cupsHeight ||
            (rgb ? (h.cupsBitsPerColor != 8 || h.cupsColorOrder != CUPS_ORDER_CHUNKED)
                 : ((h.cupsBitsPerColor != 1 && !gray8) || (color && h.cupsColorOrder != CUPS_ORDER_BANDED)))) {
            fprintf(stderr, "ERROR: rastertofoo: unexpected raster: %u bits, space %d, order %d\n",
                    h.cupsBitsPerColor, h.cupsColorSpace, h.cupsColorOrder);
            return 1;
        }
        if (rgb) {
            size_t cw = h.cupsWidth;
            if (!h.cupsBytesPerLine ||
                cw > SIZE_MAX / 3 ||
                (size_t)h.cupsBytesPerLine < cw * 3) {
                fprintf(stderr, "ERROR: rastertofoo: invalid cupsBytesPerLine %u for RGB width %u\n",
                        h.cupsBytesPerLine, h.cupsWidth);
                return 1;
            }
        } else {
            size_t min_band = gray8 ? h.cupsWidth : ((size_t)h.cupsWidth / 8) + ((h.cupsWidth & 7) != 0);
            if (!h.cupsBytesPerLine ||
                h.cupsBytesPerLine % (unsigned)n != 0 ||
                h.cupsBytesPerLine / (unsigned)n < min_band ||
                (size_t)h.cupsBytesPerLine < (size_t)n * min_band) {
                fprintf(stderr, "ERROR: rastertofoo: invalid cupsBytesPerLine %u for width %u (%d band%s)\n",
                        h.cupsBytesPerLine, h.cupsWidth, n, n == 1 ? "" : "s");
                return 1;
            }
        }
        if (!child) {
            const char *name = page_name(ppd, &h);
            char args[1024];

            if (!name || !(attr = ppdFindAttr(ppd, color ? "foo2Args" : "foo2GrayArgs", name))) {
                fprintf(stderr, "ERROR: rastertofoo: paper %ux%u is not supported\n", h.PageSize[0], h.PageSize[1]);
                return 1;
            }
            snprintf(args, sizeof(args), "%s", attr->value);
            page_pixels(args, &w, &rows);
            for (int p = 0; p < 4; p++)
                if (!(planes[p] = malloc((size_t)((w + 7) / 8) * rows))) {
                    fprintf(stderr, "ERROR: rastertofoo: out of memory\n");
                    return 1;
                }
            if (ppdFindAttr(ppd, "foo2Firmware", NULL))
                wait_for_firmware();
            fflush(stdout);
            child = start_foo2(args, &fd);
            out = fdopen(fd, "wb");
        }
        fprintf(stderr, "PAGE: %d %u\n", ++pages, h.NumCopies ? h.NumCopies : 1);
        if (rgb ? read_rgb_page(raster, &h, planes, w, rows) :
            gray8 ? read_gray_page(raster, &h, planes[0], w, rows) : read_page(raster, &h, planes, n, w, rows)) {
            fprintf(stderr, "ERROR: rastertofoo: raster ended early\n");
            return 1;
        }
        for (int p = 0; p < n; p++)
            write_plane(out, planes[p], w, rows);
    }
    if (!child) {
        fprintf(stderr, "ERROR: rastertofoo: no pages\n");
        return 1;
    }
    fclose(out);
    waitpid(child, &status, 0);
    cupsRasterClose(raster);
    ppdClose(ppd);
    if (!WIFEXITED(status) || WEXITSTATUS(status)) {
        fprintf(stderr, "ERROR: rastertofoo: encoder failed (status %d)\n", status);
        return 1;
    }
    return 0;
}
