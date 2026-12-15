/*
 * CUPS raster -> HBPL v1, for the Dell C1660w and C1760nw color LED printers.
 *
 *   cgpdftoraster -> rastertohbpl1 -> printer
 *
 * The encoder and color tables in build/hbpl1/ are copied unchanged from
 * warpgatelabs/dell-c1660w-universal-mac-driver (Copyright 2026 Warpgate LLC, Apache-2.0),
 * which drives these printers from a PAPPL Printer Application. This filter feeds the same code
 * from a CUPS raster instead, and follows that application's page handling: crop each sheet to
 * the printer's imageable area, put 8 blank columns in front of every row, convert to printer
 * color with the measured tables, and send one page record per page.
 *
 * The PPD asks cgpdftoraster for 600 dpi, 8 bits per color: sRGB for color, sGray for
 * grayscale (black toner only). Copies come in the raster (*cupsManualCopies: True).
 *
 * License: Apache-2.0, same as the code it wraps.
 */
#include <cups/cups.h>
#include <cups/ppd.h>
#include <cups/raster.h>
#include <fcntl.h>
#include <limits.h>
#include <math.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "hbpl1/color.h"
#include "hbpl1/hbpl.h"

#define LEFT_PAD 8 /* blank columns the printer expects before the image */
#define MAX_RASTER_DIM 16384u /* 600 dpi pixel limit (~27.3 in, fits in uint16_t and int) */
#define MAX_BYTES_PER_LINE (MAX_RASTER_DIM * 4u) /* caps line allocation (RGB + padding) */
#define MIN_PAGE_PT 1.0
#define MAX_PAGE_PT 1966.0 /* lround(1966 * 600 / 72) == 16383 <= MAX_RASTER_DIM */

/* Named sizes the printer knows, in points, with its paper codes. Anything else is sent as a
 * custom size (code 255). Same table as warpgatelabs' Printer Application. */
static const struct { double w, h; int code; } papers[] = {
    {612, 792, 0},   /* Letter */
    {612, 1008, 1},  /* Legal */
    {595, 842, 2},   /* A4 */
    {522, 756, 3},   /* Executive */
    {297, 684, 6},   /* #10 envelope */
    {279, 540, 7},   /* Monarch envelope */
    {459, 649, 8},   /* C5 envelope */
    {312, 624, 9},   /* DL envelope */
    {516, 729, 11},  /* B5 (JIS) */
    {420, 595, 15},  /* A5 */
    {612, 936, 205}, /* Folio 8.5 x 13 in */
};

/* PPD MediaType choice -> PJL @MSIP keyword. */
static const char *const media_types[][2] = {
    {"Plain", "NORMAL"},          {"Heavyweight", "HIGHQUALITY"}, {"Cardstock", "THICK"},
    {"Coated", "COATEDPAPER2"},   {"Labels", "LABEL"},            {"Envelope", "ENVELOPE"},
};

static volatile sig_atomic_t canceled;

static void on_term(int sig)
{
    (void)sig;
    canceled = 1;
}

static int find_paper(double w, double h)
{
    for (size_t i = 0; i < sizeof papers / sizeof *papers; i++)
        if (fabs(w - papers[i].w) <= 2 && fabs(h - papers[i].h) <= 2)
            return (int)i;
    return -1;
}

static int write_buf(hbpl_buf *b)
{
    if (b->len == 0)
        return 1;
    int ok = fwrite(b->data, 1, b->len, stdout) == b->len;
    b->len = 0;
    return ok;
}

/* The choice the job asked for, else the PPD default. */
static const char *choice(ppd_file_t *ppd, const char *option)
{
    ppd_choice_t *c = ppd ? ppdFindMarkedChoice(ppd, option) : NULL;
    return c ? c->choice : NULL;
}

int main(int argc, char *argv[])
{
    if (argc < 6 || argc > 7) {
        fprintf(stderr, "Usage: %s job-id user title copies options [file]\n", argv[0]);
        return 1;
    }
    int fd = 0;
    if (argc == 7 && (fd = open(argv[6], O_RDONLY)) < 0) {
        perror("ERROR: Unable to open raster file");
        return 1;
    }
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = on_term;
    sigaction(SIGTERM, &sa, NULL);

    cups_option_t *options = NULL;
    int num_options = cupsParseOptions(argv[5], 0, &options);
    ppd_file_t *ppd = ppdOpenFile(getenv("PPD"));
    if (ppd) {
        ppdMarkDefaults(ppd);
        cupsMarkOptions(ppd, num_options, options);
    }
    const char *media = "NORMAL", *mt = choice(ppd, "MediaType"), *ts = choice(ppd, "TonerSave");
    for (size_t i = 0; mt && i < sizeof media_types / sizeof *media_types; i++)
        if (!strcmp(mt, media_types[i][0]))
            media = media_types[i][1];
    int econo = ts && !strcmp(ts, "True");

    char host[256] = "";
    if (gethostname(host, sizeof host))
        host[0] = 0;
    host[sizeof host - 1] = 0;
    char *dot = strchr(host, '.');
    if (dot)
        *dot = 0;

    cups_raster_t *ras = cupsRasterOpen(fd, CUPS_RASTER_READ);
    if (!ras) {
        fprintf(stderr, "ERROR: Unable to read the raster data\n");
        cupsFreeOptions(num_options, options);
        if (ppd)
            ppdClose(ppd);
        if (fd)
            close(fd);
        return 1;
    }
    cups_page_header2_t h;
    hbpl_buf out = {0}, data = {0};
    uint8_t *page = NULL, *line = NULL;
    size_t page_size = 0, line_size = 0;
    int pages = 0, ok = 1, color = 0;

    while (ok && !canceled && cupsRasterReadHeader2(ras, &h)) {
        int gray;
        if (h.cupsBitsPerColor != 8 || h.cupsColorOrder != CUPS_ORDER_CHUNKED) {
            fprintf(stderr, "ERROR: Unsupported raster: %u bits per color, color order %d\n",
                    h.cupsBitsPerColor, (int)h.cupsColorOrder);
            ok = 0;
            break;
        }
        switch (h.cupsColorSpace) {
        case CUPS_CSPACE_SW: case CUPS_CSPACE_W: gray = 1; break;
        case CUPS_CSPACE_SRGB: case CUPS_CSPACE_RGB: gray = 0; break;
        default:
            fprintf(stderr, "ERROR: Unsupported raster color space %d\n", (int)h.cupsColorSpace);
            ok = 0;
            continue;
        }
        uint64_t bpp_bytes = gray ? 1ULL : 3ULL;
        uint64_t min_bytes = (uint64_t)h.cupsWidth * bpp_bytes;
        if (h.HWResolution[0] != 600 || h.HWResolution[1] != 600 || h.cupsBitsPerPixel != (gray ? 8u : 24u) ||
            h.cupsWidth < 16 || h.cupsWidth > MAX_RASTER_DIM || h.cupsHeight < 16 || h.cupsHeight > MAX_RASTER_DIM ||
            (uint64_t)h.cupsBytesPerLine < min_bytes || h.cupsBytesPerLine > MAX_BYTES_PER_LINE) {
            fprintf(stderr, "ERROR: Unsupported raster: %ux%u dpi, %ux%u pixels, %u bits per pixel, %u bytes/line\n",
                    h.HWResolution[0], h.HWResolution[1], h.cupsWidth, h.cupsHeight, h.cupsBitsPerPixel,
                    h.cupsBytesPerLine);
            ok = 0;
            break;
        }
        /* The first page decides color or black toner only, as in the Printer Application. */
        if (!pages)
            color = !gray;
        int deep = color ? 4 : 1;

        /* The printer takes the imageable area, inset by 11.62 pt on named sizes and 11 pt on
         * custom ones. cgpdftoraster renders only the PPD's imageable area (the same margins);
         * a raster of the whole sheet is cropped the same way. (bx, by) is where the raster's
         * first pixel sits on the sheet, (sx, sy) where the printer's image starts in it. */
        if (!isfinite(h.cupsPageSize[0]) || !isfinite(h.cupsPageSize[1]) ||
            h.cupsPageSize[0] < 0.0f || h.cupsPageSize[1] < 0.0f ||
            !isfinite(h.cupsImagingBBox[0]) || !isfinite(h.cupsImagingBBox[1]) ||
            !isfinite(h.cupsImagingBBox[2]) || !isfinite(h.cupsImagingBBox[3])) {
            fprintf(stderr, "ERROR: Invalid page geometry on page %d\n", pages + 1);
            ok = 0;
            break;
        }
        double pw = h.cupsPageSize[0] > 0.0f ? (double)h.cupsPageSize[0] : (double)h.PageSize[0];
        double ph = h.cupsPageSize[1] > 0.0f ? (double)h.cupsPageSize[1] : (double)h.PageSize[1];
        if (!isfinite(pw) || !isfinite(ph) || pw < MIN_PAGE_PT || ph < MIN_PAGE_PT ||
            pw > MAX_PAGE_PT || ph > MAX_PAGE_PT ||
            fabs((double)h.cupsImagingBBox[0]) > MAX_PAGE_PT ||
            fabs((double)h.cupsImagingBBox[3]) > MAX_PAGE_PT) {
            fprintf(stderr, "ERROR: Unsupported page size on page %d\n", pages + 1);
            ok = 0;
            break;
        }
        int p = find_paper(pw, ph);
        double margin = p >= 0 ? 11.62 : 11.0;
        int off = (int)lround(margin * 600 / 72);
        int width = (int)lround((pw - 2 * margin) * 600 / 72);
        int height = (int)lround((ph - 2 * margin) * 600 / 72);
        int bx = (int)h.cupsWidth >= (int)lround(pw * 600 / 72) - 2 ? 0 : (int)lround(h.cupsImagingBBox[0] * 600 / 72);
        int by = (int)h.cupsHeight >= (int)lround(ph * 600 / 72) - 2 ? 0
                 : (int)lround((ph - h.cupsImagingBBox[3]) * 600 / 72);
        int sx = off - bx, sy = off - by, dx = 0;
        if (sx < 0) {   /* raster starts inside the printer's image: leave those columns blank */
            dx = -sx;
            sx = 0;
        }
        int cols = width - dx;
        if (sx + cols > (int)h.cupsWidth)
            cols = (int)h.cupsWidth - sx;
        if (width < 1 || height < 1 || cols < 1) {
            fprintf(stderr, "ERROR: Page %d is too small to print\n", pages + 1);
            ok = 0;
            break;
        }
        if (width > (int)MAX_RASTER_DIM || height > (int)MAX_RASTER_DIM) {
            fprintf(stderr, "ERROR: Page %d dimensions exceed printer limits\n", pages + 1);
            ok = 0;
            break;
        }
        int content = width + LEFT_PAD, stride = (content + 7) & ~7;
        if (sx < 0 || dx < 0 || cols <= 0 ||
            ((uint64_t)sx + (uint64_t)cols) * bpp_bytes > (uint64_t)h.cupsBytesPerLine ||
            LEFT_PAD + dx + cols > stride) {
            fprintf(stderr, "ERROR: Page %d scanline bounds are invalid\n", pages + 1);
            ok = 0;
            break;
        }
        fprintf(stderr, "DEBUG: rastertohbpl1: page %d %ux%u %s at %d,%d on a %.0fx%.0f pt sheet, paper code %d, "
                "image %dx%d\n", pages + 1, h.cupsWidth, h.cupsHeight, gray ? "gray" : "RGB", bx, by, pw, ph,
                p >= 0 ? papers[p].code : 255, width, height);

        size_t stride_sz = (size_t)stride;
        size_t height_sz = (size_t)height;
        size_t deep_sz = (size_t)deep;
        if (stride_sz > SIZE_MAX / height_sz || stride_sz * height_sz > SIZE_MAX / deep_sz) {
            fprintf(stderr, "ERROR: Page %d buffer size overflow\n", pages + 1);
            ok = 0;
            break;
        }
        size_t need = stride_sz * height_sz * deep_sz;
        if (need > page_size) {
            free(page);
            if (!(page = malloc(need))) {
                fprintf(stderr, "ERROR: Out of memory\n");
                ok = 0;
                break;
            }
            page_size = need;
        }
        memset(page, 0, need);
        if (h.cupsBytesPerLine > line_size) {
            free(line);
            if (!(line = malloc(h.cupsBytesPerLine))) {
                fprintf(stderr, "ERROR: Out of memory\n");
                ok = 0;
                break;
            }
            line_size = h.cupsBytesPerLine;
        }

        for (unsigned y = 0; y < h.cupsHeight; y++) {
            if (cupsRasterReadPixels(ras, line, h.cupsBytesPerLine) != h.cupsBytesPerLine) {
                fprintf(stderr, "ERROR: Raster data ended early on page %d\n", pages + 1);
                ok = 0;
                break;
            }
            int row = (int)y - sy;
            if (row < 0 || row >= height)
                continue;
            const uint8_t *src = line + (size_t)sx * (gray ? 1 : 3);
            uint8_t *dst = page + ((size_t)row * stride + LEFT_PAD + dx) * deep;
            if (gray)
                (color ? color_gray_to_kcmy : color_gray_to_k)(src, dst, cols);
            else
                (color ? color_rgb_to_kcmy : color_rgb_to_k)(src, dst, cols);
            if (econo)
                color_draft(dst, cols * deep);
        }
        if (!ok || canceled)
            break;

        if (hbpl_encode_page(page, stride, height, color, HBPL_PROFILE_PORTABLE, &data)) {
            fprintf(stderr, "ERROR: Unable to encode page %d\n", pages + 1);
            ok = 0;
            break;
        }
        if (!pages) {
            hbpl_job job = {
                .title = argv[3],
                .user = argv[2],
                .host = host,
                .time = time(NULL),
                .copies = 1,
                .color = color,
                .economode = econo,
                .media = media,
                .long_edge_feed = pw > ph,
            };
            ok = !hbpl_append_job_header(&out, &job) && write_buf(&out);
        }
        hbpl_page pg = {
            .paper_code = p >= 0 ? papers[p].code : 255,
            .long_edge_feed = pw > ph,
            .custom_width = (uint16_t)lround(pw * 600 / 72),
            .custom_height = (uint16_t)lround(ph * 600 / 72),
            .offset_x = (uint16_t)off,
            .offset_y = (uint16_t)off,
            .page_number = (uint32_t)pages + 1,
            .content_width = (uint32_t)content,
            .stride = (uint32_t)stride,
            .height = (uint32_t)height,
            .color = color,
        };
        ok = ok && !hbpl_append_page(&out, &pg, &data) && write_buf(&out);
        if (ok) {
            pages++;
            fprintf(stderr, "PAGE: %d 1\n", pages);
        }
    }

    if (pages)
        ok = !hbpl_append_job_trailer(&out) && write_buf(&out) && ok;
    /* A late write error (printer gone, pipe closed) shows up here, not in fwrite. */
    if (fflush(stdout) != 0)
        ok = 0;
    cupsRasterClose(ras);
    hbpl_buf_free(&out);
    hbpl_buf_free(&data);
    free(page);
    free(line);
    cupsFreeOptions(num_options, options);
    if (ppd)
        ppdClose(ppd);
    if (fd)
        close(fd);
    if (!pages && !canceled && ok) {
        fprintf(stderr, "ERROR: No pages found in the raster data\n");
        return 1;
    }
    if (!ok)
        fprintf(stderr, "ERROR: Unable to send the job to the printer\n");
    return ok || canceled ? 0 : 1;
}
